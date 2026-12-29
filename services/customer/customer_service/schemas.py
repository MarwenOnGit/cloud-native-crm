from datetime import datetime
from typing import ClassVar, Literal

from crm_common.schemas import Input, Long, Name, Output, Patch, Short
from pydantic import BaseModel, EmailStr

Status = Literal["lead", "active", "inactive"]


class CustomerCreate(Input):
    name: Name
    email: EmailStr | None = None
    phone: Short | None = None
    industry: Short | None = None
    address: Short | None = None
    city: Short | None = None
    country: Short | None = None
    notes: Long | None = None
    status: Status = "lead"


class CustomerPatch(Patch, CustomerCreate):
    required: ClassVar = frozenset({"name", "status"})
    name: Name | None = None
    status: Status | None = None


class CustomerOut(Output):
    name: str
    email: str | None
    phone: str | None
    industry: str | None
    address: str | None
    city: str | None
    country: str | None
    notes: str | None
    status: Status
    archived_at: datetime | None


class CustomerStats(BaseModel):
    total: int
    by_status: dict[Status, int]
