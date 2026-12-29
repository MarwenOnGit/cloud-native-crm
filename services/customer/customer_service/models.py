from datetime import datetime

from crm_common.db import Base, Record
from sqlalchemy import CheckConstraint, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

STATUSES = ("lead", "active", "inactive")


class Customer(Record, Base):
    __tablename__ = "customers"
    __table_args__ = (CheckConstraint(f"status IN {STATUSES}", name="ck_customers_status"),)

    name: Mapped[str] = mapped_column(String(200), index=True)
    email: Mapped[str | None] = mapped_column(String(320))
    phone: Mapped[str | None] = mapped_column(String(200))
    industry: Mapped[str | None] = mapped_column(String(200))
    address: Mapped[str | None] = mapped_column(String(200))
    city: Mapped[str | None] = mapped_column(String(200))
    country: Mapped[str | None] = mapped_column(String(200))
    notes: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), index=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
