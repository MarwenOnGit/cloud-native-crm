import uuid

from crm_common.db import Base, Record
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column


class Contact(Record, Base):
    __tablename__ = "contacts"

    # No foreign key: customers live in another service's database.
    customer_id: Mapped[uuid.UUID] = mapped_column(index=True)
    first_name: Mapped[str] = mapped_column(String(200))
    last_name: Mapped[str] = mapped_column(String(200), index=True)
    email: Mapped[str | None] = mapped_column(String(320))
    phone: Mapped[str | None] = mapped_column(String(200))
    job_title: Mapped[str | None] = mapped_column(String(200))
