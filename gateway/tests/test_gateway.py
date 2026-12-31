import os

import httpx
import pytest
from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

for name in ("CUSTOMER", "CONTACT", "DEAL", "ACTIVITY"):
    os.environ[f"{name}_SERVICE_URL"] = f"http://{name.lower()}-service"

from gateway_app.main import app  # noqa: E402


@pytest.fixture
def api():
    with TestClient(app) as client:

        def upstream(handler):
            app.state.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
            return client

        yield upstream


def test_forwards_request_and_answer(api):
    seen = {}

    def handler(request):
        seen.update(url=str(request.url), body=request.content, id=request.headers["x-request-id"])
        return httpx.Response(422, json={"detail": "bad"})

    response = api(handler).post(
        "/api/deals?a=1%202", json={"title": "x"}, headers={"X-Request-ID": "trace-1"}
    )
    assert (response.status_code, response.json()) == (422, {"detail": "bad"})
    assert seen == {
        "url": "http://deal-service/deals?a=1%202",
        "body": b'{"title":"x"}',
        "id": "trace-1",
    }


@pytest.mark.parametrize("path", ["/api/metrics", "/api/customers/a/b", "/api/customers/a%2Fb"])
def test_unknown_routes_are_not_forwarded(api, path):
    def handler(request):
        raise AssertionError(f"forwarded to {request.url}")

    assert api(handler).get(path).status_code == 404


@pytest.mark.parametrize(
    ("error", "status"), [(httpx.ConnectError("x"), 503), (httpx.ReadTimeout("x"), 504)]
)
def test_failures(api, error, status):
    def handler(request):
        raise error

    assert api(handler).get("/api/customers").status_code == status


def test_dashboard_survives_a_failed_service(api):
    def handler(request):
        if request.url.host == "deal-service":
            raise httpx.ConnectError("down")
        if request.url.path == "/activities":
            assert request.url.params["status"] == "done"  # planned ones are not recent
            return httpx.Response(200, json={"items": [], "total": 0})
        return httpx.Response(200, json={"total": 3})

    assert api(handler).get("/api/dashboard").json() == {
        "customers": {"total": 3},
        "deals": None,
        "activities": {"total": 3},
        "recent_activities": [],
        "unavailable": ["deals"],
    }


def test_counts_failed_calls_to_a_service(api):
    def count(outcome):
        labels = {"resource": "deals", "outcome": outcome}
        return REGISTRY.get_sample_value("crm_upstream_requests_total", labels) or 0

    answers = iter([200, 422, 500])

    def handler(request):
        if (status := next(answers, None)) is None:
            raise httpx.ConnectError("down")
        return httpx.Response(status, json={})

    ok, error = count("ok"), count("error")
    client = api(handler)
    for _ in range(4):
        client.get("/api/deals")
    assert (count("ok") - ok, count("error") - error) == (2, 2)


def test_counts_the_open_pages_of_the_shop(api):
    def handler(request):
        raise AssertionError(f"forwarded to {request.url}")

    before = REGISTRY.get_sample_value("crm_shop_heartbeats_total")
    assert api(handler).post("/api/presence").status_code == 204
    assert REGISTRY.get_sample_value("crm_shop_heartbeats_total") == before + 1
