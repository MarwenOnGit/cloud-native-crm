import uuid
from datetime import datetime
from typing import Annotated

from fastapi import Query
from pydantic import BaseModel, ConfigDict, StringConstraints, model_validator

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Long = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]
Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Patch(Input):
    """Fields are optional to send; those in `required` cannot be set to null."""

    @model_validator(mode="after")
    def reject_null(self):
        for field in self.model_fields_set & getattr(self, "required", frozenset()):
            if getattr(self, field) is None:
                raise ValueError(f"{field} cannot be null")
        return self


class Output(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    created_at: datetime
    updated_at: datetime


class Page[T](BaseModel):
    items: list[T]
    total: int
