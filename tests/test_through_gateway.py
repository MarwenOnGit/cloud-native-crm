"""Every module through the gateway, on real services and PostgreSQL.

Set BASE_URL to run against Docker Compose or Kubernetes. Records are removed afterwards
(customers are archived).
"""

import pytest


def post(api, resource, body):
    response = api.post(f"/api/{resource}", json=body)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def customer(api):
    customer = post(api, "customers", {"name": "Integration test"})
    yield customer
    api.delete(f"/api/customers/{customer['id']}")


@pytest.mark.parametrize(
    ("resource", "body", "change"),
    [
        ("contacts", {"first_name": "Amira", "last_name": "Test"}, {"job_title": "CTO"}),
        ("deals", {"title": "Test deal", "value": "10.00"}, {"stage": "won"}),
        ("activities", {"type": "call", "subject": "Test call"}, {"status": "done"}),
    ],
)
def test_crud_of_linked_records(api, customer, resource, body, change):
    created = post(api, resource, body | {"customer_id": customer["id"]})
    url = f"/api/{resource}/{created['id']}"
    listed = api.get(f"/api/{resource}", params={"customer_id": customer["id"]}).json()
    assert [item["id"] for item in listed["items"]] == [created["id"]]
    assert api.patch(url, json=change).json().items() >= change.items()
    assert api.get(url).json().items() >= change.items()
    assert api.delete(url).status_code == 204
    assert api.get(url).status_code == 404


def test_customer_crud_and_archive_blocks_new_records(api, customer):
    url = f"/api/customers/{customer['id']}"
    assert api.patch(url, json={"city": "Tunis"}).json()["city"] == "Tunis"
    assert api.delete(url).status_code == 204
    assert api.get(url).json()["archived_at"]
    deal = {"customer_id": customer["id"], "title": "Late", "value": "1"}
    assert api.post("/api/deals", json=deal).status_code == 422


def test_dashboard_reflects_new_data(api, customer):
    before = api.get("/api/dashboard").json()
    deal = post(api, "deals", {"customer_id": customer["id"], "title": "Big", "value": "250.00"})
    after = api.get("/api/dashboard").json()
    api.delete(f"/api/deals/{deal['id']}")
    assert after["unavailable"] == []
    assert after["customers"]["total"] >= 1
    assert after["deals"]["active"] == before["deals"]["active"] + 1
    gained = float(after["deals"]["pipeline_value"]) - float(before["deals"]["pipeline_value"])
    assert gained == pytest.approx(250)


def test_other_modules_survive_a_stopped_service(api, stack, customer):
    """Runs last: it stops customer-service."""
    if stack is None:
        pytest.skip("only possible on the local stack")
    contact = post(
        api, "contacts", {"customer_id": customer["id"], "first_name": "A", "last_name": "B"}
    )
    stack["customer"].terminate()
    stack["customer"].wait(timeout=10)
    assert api.get("/api/customers").status_code == 503
    assert api.get(f"/api/contacts/{contact['id']}").status_code == 200
    body = {"customer_id": customer["id"], "title": "x", "value": "1"}
    assert api.post("/api/deals", json=body).status_code == 503
    dashboard = api.get("/api/dashboard").json()
    assert dashboard["unavailable"] == ["customers"]
    assert dashboard["deals"] is not None
