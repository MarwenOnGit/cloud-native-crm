import json

from crm_common.app import create_app
from fastapi.testclient import TestClient


def broken():
    raise ConnectionError("password=hunter2")


def test_metrics_use_the_route_template_not_the_url():
    app = create_app("svc-metrics")

    @app.get("/things/{id}")
    def thing(id: str):
        return id

    client = TestClient(app)
    client.get("/things/123")
    client.get("/nope/456")
    metrics = client.get("/metrics").text
    assert 'route="/things/{id}",service="svc-metrics",status="200"} 1.0' in metrics
    assert 'route="unmatched"' in metrics
    assert "/things/123" not in metrics and "/nope" not in metrics


def test_crash_is_counted_as_500():
    app = create_app("svc-crash")

    @app.get("/boom")
    def boom():
        raise RuntimeError

    client = TestClient(app, raise_server_exceptions=False)
    assert client.get("/boom").status_code == 500
    assert 'route="/boom",service="svc-crash",status="500"} 1.0' in client.get("/metrics").text


def test_readiness_fails_without_leaking_details_while_liveness_passes():
    client = TestClient(create_app("svc-ready", ready=broken))
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert "hunter2" not in response.text
    assert client.get("/health/live").json() == {"status": "ok", "version": "dev"}


def test_request_id_is_kept_when_valid_and_replaced_when_not(capsys):
    client = TestClient(create_app("svc-ids"))
    assert client.get("/x", headers={"X-Request-ID": "abc-1"}).headers["x-request-id"] == "abc-1"
    line = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert (line["request_id"], line["service"], line["status"]) == ("abc-1", "svc-ids", 404)
    assert client.get("/x", headers={"X-Request-ID": "a b"}).headers["x-request-id"] != "a b"
