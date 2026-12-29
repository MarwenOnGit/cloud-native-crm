"""Database session, base columns and helpers. Holds no tables."""

import os
import uuid
from collections.abc import Iterator
from datetime import datetime
from functools import cache

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import DateTime, Engine, Select, create_engine, func, select, text
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


class Base(DeclarativeBase):
    pass


class Record:
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


@cache
def engine() -> Engine:
    # pre_ping replaces connections that died when PostgreSQL restarted
    return create_engine(
        os.environ["DATABASE_URL"],
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
        # PostgreSQL accepts 100 connections in total. No overflow: under load, those connections
        # would be opened and closed again and again.
        pool_size=7,
        max_overflow=0,
    )


def get_session() -> Iterator[Session]:
    with Session(engine(), expire_on_commit=False) as session:
        yield session


def check_database() -> None:
    with engine().connect() as connection:
        connection.execute(text("SELECT 1"))


def get_or_404[T](session: Session, model: type[T], id: uuid.UUID) -> T:
    record = session.get(model, id)
    if record is None:
        raise HTTPException(404, f"{model.__name__} not found")
    return record


def page(session: Session, query: Select, order_by, limit: int, offset: int) -> dict:
    total = session.scalar(select(func.count()).select_from(query.order_by(None).subquery()))
    items = session.scalars(query.order_by(*order_by).limit(limit).offset(offset)).all()
    return {"items": items, "total": total}


def save(session: Session, record: Base, changes: BaseModel | None = None) -> Base:
    if changes is not None:
        for field, value in changes.model_dump(exclude_unset=True).items():
            setattr(record, field, value)
    session.add(record)
    session.commit()
    session.refresh(record)
    return record


def contains(term: str) -> str:
    """LIKE pattern matching `term` literally. Use with escape='\\\\'."""
    escaped = term.replace("\\", "\\\\").replace("%", r"\%").replace("_", r"\_")
    return f"%{escaped}%"
