from uuid import uuid4

import httpx
import pytest
from crm_common.testing import clean_tables, customer_service, database  # noqa: F401
from fastapi.testclient import TestClient


@pytest.fixture
def api(database, customer_service):  # noqa: F811
    from activity_service.main import app

    return TestClient(app)


def create(api, **fields):
    body = {"customer_id": str(uuid4()), "type": "call", "subject": "Intro"} | fields
    response = api.post("/activities", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def test_crud(api):
    activity = create(api)
    assert activity["due_at"]
    url = f"/activities/{activity['id']}"
    updated = api.patch(url, json={"status": "done", "notes": "Went well"}).json()
    assert (updated["status"], updated["due_at"]) == ("done", activity["due_at"])
    assert api.get(url).json() == updated
    assert api.delete(url).status_code == 204
    assert api.get(url).status_code == 404


def test_newest_first_with_filters(api):
    old = create(api, due_at="2020-01-01T10:00:00+01:00", status="done")
    new = create(api, due_at="2030-01-01T10:00:00Z", type="meeting")
    ids = lambda query: [a["id"] for a in api.get(f"/activities?{query}").json()["items"]]  # noqa: E731
    assert ids("") == [new["id"], old["id"]]
    assert ids("status=done") == [old["id"]]
    assert ids("type=meeting") == [new["id"]]
    assert ids(f"customer_id={old['customer_id']}") == [old["id"]]


def test_date_without_timezone_is_rejected(api):
    body = {"customer_id": str(uuid4()), "type": "call", "subject": "x"}
    response = api.post("/activities", json=body | {"due_at": "2030-01-01T10:00:00"})
    assert response.status_code == 422


def test_stats(api):
    create(api, due_at="2020-01-01T00:00:00Z")
    create(api, due_at="2099-01-01T00:00:00Z")
    create(api, status="done")
    assert api.get("/activities/stats").json() == {"planned": 2, "overdue": 1, "done": 1}


def test_unavailable_customer_service(api, customer_service):  # noqa: F811
    customer_service.handler = lambda _: httpx.Response(502)
    body = {"customer_id": str(uuid4()), "type": "call", "subject": "x"}
    assert api.post("/activities", json=body).status_code == 503
