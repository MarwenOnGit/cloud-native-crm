import uuid
from datetime import date
from decimal import Decimal
from typing import Annotated, ClassVar, Literal

from crm_common.schemas import Input, Name, Output, Patch
from pydantic import BaseModel, Field

Stage = Literal["lead", "qualified", "proposal", "negotiation", "won", "lost"]
Value = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]


class DealFields(Input):
    title: Name
    value: Value
    stage: Stage = "lead"
    expected_close_date: date | None = None


class DealCreate(DealFields):
    customer_id: uuid.UUID


class DealPatch(Patch, DealFields):
    required: ClassVar = frozenset({"title", "value", "stage"})
    title: Name | None = None
    value: Value | None = None
    stage: Stage | None = None


class DealOut(Output):
    customer_id: uuid.UUID
    title: str
    value: Decimal
    stage: Stage
    expected_close_date: date | None


class StageStats(BaseModel):
    stage: Stage
    count: int
    value: Decimal


class DealStats(BaseModel):
    active: int
    pipeline_value: Decimal
    won_value: Decimal
    win_rate: float | None
    by_stage: list[StageStats]
