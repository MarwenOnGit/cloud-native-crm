"""Shared Alembic environment."""

from alembic import context
from sqlalchemy import text

from .db import Base, engine

LOCK_KEY = 7_265_001


def run() -> None:
    with engine().connect() as connection:
        # Replicas starting together queue here; the lock ends with the transaction.
        with connection.begin():
            connection.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": LOCK_KEY})
            context.configure(connection=connection, target_metadata=Base.metadata)
            context.run_migrations()
