from uuid import uuid4

import httpx
import pytest
from crm_common.testing import clean_tables, customer_service, database  # noqa: F401
from fastapi.testclient import TestClient


@pytest.fixture
def api(database, customer_service):  # noqa: F811
    from contact_service.main import app

    return TestClient(app)


def create(api, **fields):
    body = {"customer_id": str(uuid4()), "first_name": "Amira", "last_name": "Trabelsi"} | fields
    response = api.post("/contacts", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def test_crud(api):
    contact = create(api, email="amira@acme.tn")
    url = f"/contacts/{contact['id']}"
    updated = api.patch(url, json={"job_title": "CTO"}).json()
    assert (updated["job_title"], updated["email"]) == ("CTO", "amira@acme.tn")
    assert api.get(url).json() == updated
    assert api.delete(url).status_code == 204
    assert api.get(url).status_code == 404


def test_filter_and_search(api):
    contact = create(api)
    create(api, first_name="Sami", last_name="Gharbi")
    for query in ("q=amira trab", f"customer_id={contact['customer_id']}"):
        assert [c["id"] for c in api.get(f"/contacts?{query}").json()["items"]] == [contact["id"]]


def test_customer_cannot_be_changed(api):
    url = f"/contacts/{create(api)['id']}"
    assert api.patch(url, json={"customer_id": str(uuid4())}).status_code == 422


def test_only_creation_needs_customer_service(api, customer_service):  # noqa: F811
    contact = create(api)
    customer_service.handler = lambda _: httpx.Response(500)
    body = {"customer_id": str(uuid4()), "first_name": "A", "last_name": "B"}
    assert api.post("/contacts", json=body).status_code == 503
    assert api.get("/contacts").json()["total"] == 1
    assert api.patch(f"/contacts/{contact['id']}", json={"phone": "1"}).status_code == 200
