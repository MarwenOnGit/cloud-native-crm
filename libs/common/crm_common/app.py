"""Application factory: request IDs, JSON logs, metrics and health endpoints."""

import json
import logging
import os
import re
import sys
import time
import uuid
from collections.abc import Callable
from contextvars import ContextVar

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from sqlalchemy.exc import DataError

request_id: ContextVar[str] = ContextVar("request_id", default="-")
VALID_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")
QUIET_PATHS = {"/health/live", "/health/ready", "/metrics"}

REQUESTS = Counter("http_requests_total", "HTTP requests", ["service", "method", "route", "status"])
LATENCY = Histogram(
    "http_request_duration_seconds", "HTTP request duration", ["service", "method", "route"]
)

BUILD = Gauge("crm_build_info", "Version of the running code", ["service", "version"])

log = logging.getLogger("crm")


class JsonFormatter(logging.Formatter):
    def __init__(self, service: str):
        super().__init__()
        self.service = service

    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "time": self.formatTime(record),
            "level": record.levelname,
            "service": self.service,
            "request_id": request_id.get(),
            "message": record.getMessage(),
            **getattr(record, "fields", {}),
        }
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        return json.dumps(entry)


def configure_logging(service: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter(service))
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO").upper(), handlers=[handler], force=True
    )
    # Uvicorn installs its own text handlers before it loads the application.
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers.clear()
        logging.getLogger(name).propagate = True
    # The middleware below already writes one line per request.
    logging.getLogger("uvicorn.access").disabled = True
    logging.getLogger("httpx").setLevel(logging.WARNING)


class ObservabilityMiddleware:
    def __init__(self, app, service: str):
        self.app = app
        self.service = service

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        incoming = dict(scope["headers"]).get(b"x-request-id", b"").decode("latin-1")
        rid = incoming if VALID_REQUEST_ID.fullmatch(incoming) else uuid.uuid4().hex
        request_id.set(rid)
        status = 500
        start = time.perf_counter()

        async def send_with_id(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message["headers"] = [*message["headers"], (b"x-request-id", rid.encode())]
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            if scope["path"] not in QUIET_PATHS:
                elapsed = time.perf_counter() - start
                # The route template, not the URL: IDs in labels would create endless series.
                route = getattr(scope.get("route"), "path", "unmatched")
                method = scope["method"]
                REQUESTS.labels(self.service, method, route, status).inc()
                LATENCY.labels(self.service, method, route).observe(elapsed)
                log.info(
                    "request",
                    extra={
                        "fields": {
                            "method": method,
                            "path": scope["path"],
                            "status": status,
                            "duration_ms": round(elapsed * 1000, 1),
                        }
                    },
                )


def create_app(service: str, ready: Callable[[], None] = lambda: None, **kwargs) -> FastAPI:
    """`ready` raises when the service cannot take traffic."""
    configure_logging(service)
    version = os.environ.get("APP_VERSION", "dev")  # set when the image is built
    BUILD.labels(service, version).set(1)
    app = FastAPI(title=service, version=version, **kwargs)
    app.add_middleware(ObservabilityMiddleware, service=service)

    @app.exception_handler(DataError)
    def invalid_value(request: Request, error: DataError):
        # A null character or a huge number: the caller's mistake, not a failure of the service
        return JSONResponse({"detail": "A value cannot be stored or searched"}, 422)

    @app.get("/health/live", tags=["operations"])
    def live():
        return {"status": "ok", "version": version}

    @app.get("/health/ready", tags=["operations"])
    def readiness(response: Response):
        try:
            ready()
        except Exception as error:
            log.warning("not ready: %s", type(error).__name__)
            response.status_code = 503
            return {"status": "unavailable"}
        return {"status": "ok"}

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app
