from uuid import uuid4

import pytest
from crm_common.testing import clean_tables, database  # noqa: F401
from fastapi.testclient import TestClient


@pytest.fixture
def api(database):  # noqa: F811
    from customer_service.main import app

    return TestClient(app)


def create(api, **fields):
    response = api.post("/customers", json={"name": "Acme"} | fields)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_read_update(api):
    customer = create(api, email="hello@acme.tn", city="Tunis")
    assert customer["status"] == "lead"
    url = f"/customers/{customer['id']}"
    updated = api.patch(url, json={"status": "active", "city": None}).json()
    assert (updated["status"], updated["city"]) == ("active", None)
    assert updated["email"] == "hello@acme.tn"
    assert api.get(url).json() == updated


def test_archived_customer_is_hidden_but_readable(api):
    customer = create(api)
    url = f"/customers/{customer['id']}"
    assert api.delete(url).status_code == 204
    archived_at = api.get(url).json()["archived_at"]
    assert archived_at
    assert api.delete(url).status_code == 204
    assert api.get(url).json()["archived_at"] == archived_at
    assert api.get("/customers").json() == {"items": [], "total": 0}
    assert api.get("/customers?include_archived=true").json()["total"] == 1
    assert api.patch(url, json={"name": "New"}).status_code == 409
    assert api.get("/customers/stats").json()["total"] == 0


def test_search_filter_and_paging(api):
    create(api, name="Beta", status="active", industry="Energy")
    create(api, name="Alpha", status="active")
    create(api, name="100% Pure")
    names = lambda query: [c["name"] for c in api.get(f"/customers{query}").json()["items"]]  # noqa: E731
    assert names("") == ["100% Pure", "Alpha", "Beta"]
    assert names("?q=energy") == ["Beta"]
    assert names("?q=%25") == ["100% Pure"]
    assert names("?status=active&limit=1&offset=1") == ["Beta"]
    assert api.get("/customers?limit=1").json()["total"] == 3


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"name": "  "},
        {"name": "A", "email": "nope"},
        {"name": "A", "status": "vip"},
        {"name": "A", "archived_at": "2026-01-01T00:00:00Z"},
    ],
)
def test_invalid_input_is_rejected(api, body):
    assert api.post("/customers", json=body).status_code == 422


def test_required_field_cannot_be_cleared(api):
    customer = create(api)
    assert api.patch(f"/customers/{customer['id']}", json={"name": None}).status_code == 422


def test_unknown_customer(api):
    assert api.get(f"/customers/{uuid4()}").status_code == 404


def test_stats(api):
    create(api, status="active")
    create(api)
    assert api.get("/customers/stats").json() == {
        "total": 2,
        "by_status": {"lead": 1, "active": 1, "inactive": 0},
    }


def test_lookup_by_ids(api):
    first, second = create(api, name="A"), create(api, name="B")
    create(api, name="C")
    page = api.get("/customers", params={"id": [first["id"], second["id"]]}).json()
    assert [c["name"] for c in page["items"]] == ["A", "B"]
