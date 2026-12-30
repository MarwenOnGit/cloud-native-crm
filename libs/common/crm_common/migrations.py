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
            # A cancelled release leaves its migration behind. The current version must still start
            # on that newer database; its schema only has to stay compatible.
            migration = context.get_context()
            known = {script.revision for script in context.script.walk_revisions()}
            newer = set(migration.get_current_heads()) - known
            if newer and migration.opts.get("destination_rev") == "head":
                print(f"database is at {newer}, newer than this version: nothing to migrate")
                return
            context.run_migrations()
