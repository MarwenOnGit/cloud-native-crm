import uuid
from datetime import date
from decimal import Decimal

from crm_common.db import Base, Record
from sqlalchemy import CheckConstraint, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

STAGES = ("lead", "qualified", "proposal", "negotiation", "won", "lost")
CLOSED = ("won", "lost")


class Deal(Record, Base):
    __tablename__ = "deals"
    __table_args__ = (
        CheckConstraint(f"stage IN {STAGES}", name="ck_deals_stage"),
        CheckConstraint("value >= 0", name="ck_deals_value"),
    )

    # No foreign key: customers live in another service's database.
    customer_id: Mapped[uuid.UUID] = mapped_column(index=True)
    title: Mapped[str] = mapped_column(String(200))
    value: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    stage: Mapped[str] = mapped_column(String(20), index=True)
    expected_close_date: Mapped[date | None]
