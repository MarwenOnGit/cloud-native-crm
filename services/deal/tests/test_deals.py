from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from alembic import command
from alembic.config import Config
from alembic.util import CommandError
from crm_common.testing import clean_tables, customer_service, database  # noqa: F401
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text


@pytest.fixture
def api(database, customer_service):  # noqa: F811
    from deal_service.main import app

    return TestClient(app)


def create(api, **fields):
    body = {"customer_id": str(uuid4()), "title": "Licences", "value": "100.50"} | fields
    response = api.post("/deals", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def test_crud(api):
    deal = create(api, expected_close_date="2027-03-01")
    url = f"/deals/{deal['id']}"
    updated = api.patch(url, json={"stage": "won"}).json()
    assert (updated["stage"], updated["value"]) == ("won", "100.50")
    assert api.get(url).json() == updated
    assert api.delete(url).status_code == 204
    assert api.get(url).status_code == 404


def test_filters(api):
    deal = create(api, title="Audit", stage="proposal")
    create(api)
    for query in ("q=aud", "stage=proposal", f"customer_id={deal['customer_id']}"):
        assert [d["id"] for d in api.get(f"/deals?{query}").json()["items"]] == [deal["id"]]


@pytest.mark.parametrize("value", ["-1", "1.234", "99999999999", "NaN"])
def test_invalid_value(api, value):
    body = {"customer_id": str(uuid4()), "title": "x", "value": value}
    assert api.post("/deals", json=body).status_code == 422


def test_stats(api):
    for stage, value in [("lead", "0.10"), ("proposal", "0.20"), ("won", "50"), ("lost", "70")]:
        create(api, stage=stage, value=value)
    stats = api.get("/deals/stats").json()
    assert stats["active"] == 2
    assert stats["pipeline_value"] == "0.30"
    assert stats["won_value"] == "50.00"
    assert stats["win_rate"] == 0.5
    assert [row["count"] for row in stats["by_stage"]] == [1, 0, 1, 0, 1, 1]


def test_stats_without_deals(api):
    stats = api.get("/deals/stats").json()
    assert (stats["active"], stats["win_rate"]) == (0, None)


def test_unknown_customer(api, customer_service):  # noqa: F811
    customer_service.handler = lambda _: httpx.Response(404)
    body = {"customer_id": str(uuid4()), "title": "x", "value": "1"}
    assert api.post("/deals", json=body).status_code == 422
    assert api.get("/deals").json()["total"] == 0


def test_business_metrics(api):
    create(api, stage="proposal", value="1500.50")
    metrics = api.get("/metrics").text
    assert 'crm_deals_value_tnd{stage="proposal"} 1500.5' in metrics
    assert 'crm_deals{stage="won"} 0.0' in metrics


def test_metrics_without_database_show_no_false_zero(api, monkeypatch):
    unreachable = create_engine("postgresql+psycopg://x:x@127.0.0.1:1/x")
    monkeypatch.setattr("deal_service.metrics.engine", lambda: unreachable)
    response = api.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text
    assert "crm_deals" not in response.text


@pytest.mark.parametrize("query", ["q=%00", "offset=99999999999999999999"])
def test_values_the_database_cannot_hold_are_the_callers_mistake(api, query):
    assert api.get(f"/deals?{query}").status_code == 422


def test_an_older_version_starts_on_a_newer_database(database):  # noqa: F811
    """A cancelled release leaves its migration behind; the current version must still restart."""
    config = Config(Path(__file__).parent.parent / "alembic.ini")

    def stamp(revision):
        with database.begin() as connection:
            query = text("UPDATE alembic_version SET version_num = :r RETURNING version_num")
            assert connection.scalar(query, {"r": revision}) == revision

    stamp("from_a_newer_version")
    try:
        command.upgrade(config, "head")
        with pytest.raises(CommandError):  # only the start-up command is tolerant
            command.check(config)
    finally:
        stamp("0001")
