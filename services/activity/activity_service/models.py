import uuid
from datetime import datetime

from crm_common.db import Base, Record
from sqlalchemy import CheckConstraint, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

TYPES = ("call", "email", "meeting", "task", "note")
STATUSES = ("planned", "done", "cancelled")


class Activity(Record, Base):
    __tablename__ = "activities"
    __table_args__ = (
        CheckConstraint(f"type IN {TYPES}", name="ck_activities_type"),
        CheckConstraint(f"status IN {STATUSES}", name="ck_activities_status"),
    )

    # No foreign key: customers live in another service's database.
    customer_id: Mapped[uuid.UUID] = mapped_column(index=True)
    type: Mapped[str] = mapped_column(String(20))
    subject: Mapped[str] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), index=True)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
