"""Pytest fixtures: each service's tests run on a real, disposable PostgreSQL."""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from alembic.util import CommandError

POSTGRES_IMAGE = "postgres:17.12-alpine"


@pytest.fixture(scope="session")
def database(request):
    from testcontainers.postgres import PostgresContainer

    from crm_common.db import engine

    service_dir = Path(request.config.args[0]).resolve()
    service_dir = next(
        p for p in [service_dir, *service_dir.parents] if (p / "alembic.ini").exists()
    )
    with PostgresContainer(POSTGRES_IMAGE, driver="psycopg") as postgres:
        os.environ["DATABASE_URL"] = postgres.get_connection_url()
        config = Config(service_dir / "alembic.ini")
        command.upgrade(config, "head")
        try:
            command.check(config)
        except CommandError as error:
            pytest.fail(f"models and migrations differ: {error}")
        yield engine()
        engine().dispose()


@pytest.fixture(autouse=True)
def clean_tables(database):
    from crm_common.db import Base

    yield
    with database.begin() as connection:
        for table in Base.metadata.sorted_tables:
            connection.execute(table.delete())


@pytest.fixture
def customer_service(monkeypatch):
    """Replaces customer-service; tests change `handler` to simulate its answers."""
    import httpx

    from crm_common import customers

    class Fake:
        @staticmethod
        def handler(request):
            return httpx.Response(200, json={"archived_at": None})

    fake = Fake()
    client = httpx.Client(
        base_url="http://customer-service:8001",
        transport=httpx.MockTransport(lambda request: fake.handler(request)),
    )
    monkeypatch.setattr(customers, "client", lambda: client)
    return fake
