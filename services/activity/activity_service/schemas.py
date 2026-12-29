import uuid
from datetime import UTC, datetime
from typing import ClassVar, Literal

from crm_common.schemas import Input, Long, Name, Output, Patch
from pydantic import AwareDatetime, BaseModel, Field

Type = Literal["call", "email", "meeting", "task", "note"]
Status = Literal["planned", "done", "cancelled"]


class ActivityFields(Input):
    type: Type
    subject: Name
    notes: Long | None = None
    status: Status = "planned"
    due_at: AwareDatetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="When it is scheduled, or when it happened",
    )


class ActivityCreate(ActivityFields):
    customer_id: uuid.UUID


class ActivityPatch(Patch, ActivityFields):
    required: ClassVar = frozenset({"type", "subject", "status", "due_at"})
    type: Type | None = None
    subject: Name | None = None
    status: Status | None = None
    due_at: AwareDatetime | None = None


class ActivityOut(Output):
    customer_id: uuid.UUID
    type: Type
    subject: str
    notes: str | None
    status: Status
    due_at: datetime


class ActivityStats(BaseModel):
    planned: int
    overdue: int
    done: int
