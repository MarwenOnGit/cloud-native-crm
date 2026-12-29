import uuid
from typing import ClassVar

from crm_common.schemas import Input, Name, Output, Patch, Short
from pydantic import EmailStr


class ContactFields(Input):
    first_name: Name
    last_name: Name
    email: EmailStr | None = None
    phone: Short | None = None
    job_title: Short | None = None


class ContactCreate(ContactFields):
    customer_id: uuid.UUID


class ContactPatch(Patch, ContactFields):
    required: ClassVar = frozenset({"first_name", "last_name"})
    first_name: Name | None = None
    last_name: Name | None = None


class ContactOut(Output):
    customer_id: uuid.UUID
    first_name: str
    last_name: str
    email: str | None
    phone: str | None
    job_title: str | None
