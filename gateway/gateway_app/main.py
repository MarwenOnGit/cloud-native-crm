import asyncio
import logging
import os
from contextlib import asynccontextmanager

import httpx
from crm_common.app import create_app, request_id
from crm_common.http import options
from fastapi import FastAPI, HTTPException, Request, Response
from prometheus_client import Counter

log = logging.getLogger("crm")

# Seen from the caller's side, so it still counts when the service itself is gone.
UPSTREAM = Counter(
    "crm_upstream_requests_total", "Calls from the gateway to a service", ["resource", "outcome"]
)

# Each open page of the shop calls every 5 seconds. A counter, so that replicas can be added up:
# users now = calls per second x 5
HEARTBEATS = Counter("crm_shop_heartbeats_total", "Signals from the open pages of the shop")

SERVICES = {
    "customers": os.environ["CUSTOMER_SERVICE_URL"],
    "contacts": os.environ["CONTACT_SERVICE_URL"],
    "deals": os.environ["DEAL_SERVICE_URL"],
    "activities": os.environ["ACTIVITY_SERVICE_URL"],
}
for name in SERVICES:
    for outcome in ("ok", "error"):
        UPSTREAM.labels(name, outcome)  # start at 0, so the very first failure is visible

DASHBOARD = {
    "customers": "/customers/stats",
    "deals": "/deals/stats",
    "activities": "/activities/stats",
    "recent_activities": "/activities?status=done&limit=5",
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient(**options(httpx.AsyncHTTPTransport, "5")) as client:
        app.state.client = client
        yield


app = create_app("gateway", lifespan=lifespan)


async def call(client: httpx.AsyncClient, method: str, resource: str, target: str, **kwargs):
    headers = kwargs.pop("headers", {}) | {"X-Request-ID": request_id.get()}
    try:
        response = await client.request(
            method, SERVICES[resource] + target, headers=headers, **kwargs
        )
        UPSTREAM.labels(resource, "error" if response.status_code >= 500 else "ok").inc()
        return response
    except httpx.TimeoutException as error:
        UPSTREAM.labels(resource, "error").inc()
        log.warning("timeout calling %s: %s", resource, type(error).__name__)
        raise HTTPException(504, f"The {resource} service took too long to answer") from error
    except httpx.TransportError as error:
        UPSTREAM.labels(resource, "error").inc()
        log.warning("cannot reach %s: %s", resource, type(error).__name__)
        raise HTTPException(503, f"The {resource} service is unavailable") from error


@app.get("/api/dashboard")
async def dashboard(request: Request):
    async def section(target: str):
        resource = target[1:].partition("?")[0].partition("/")[0]
        response = await call(request.app.state.client, "GET", resource, target)
        response.raise_for_status()
        return response.json()

    results = await asyncio.gather(*map(section, DASHBOARD.values()), return_exceptions=True)
    data = {}
    for name, result in zip(DASHBOARD, results, strict=True):
        if isinstance(result, (HTTPException, httpx.HTTPStatusError)):
            result = None
        elif isinstance(result, BaseException):
            raise result
        data[name] = result
    if data["recent_activities"]:
        data["recent_activities"] = data["recent_activities"]["items"]
    data["unavailable"] = [name for name in DASHBOARD if data[name] is None]
    return data


@app.post("/api/presence", status_code=204)
async def presence():
    HEARTBEATS.inc()


@app.api_route("/api/{resource}", methods=["GET", "POST"])
@app.api_route("/api/{resource}/{item}", methods=["GET", "PATCH", "DELETE"])
async def proxy(request: Request, resource: str, item: str | None = None):
    if resource not in SERVICES:
        raise HTTPException(404, "Not found")
    # raw_path keeps the encoding, so an encoded slash cannot reach another route
    target = request.scope["raw_path"].decode("ascii").removeprefix("/api")
    if request.url.query:
        target += f"?{request.url.query}"
    headers = {}
    if "content-type" in request.headers:
        headers["Content-Type"] = request.headers["content-type"]
    upstream = await call(
        request.app.state.client,
        request.method,
        resource,
        target,
        content=await request.body(),
        headers=headers,
    )
    return Response(
        upstream.content, upstream.status_code, media_type=upstream.headers.get("content-type")
    )
