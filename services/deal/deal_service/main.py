import uuid
from decimal import Decimal
from typing import Annotated

from crm_common.app import create_app
from crm_common.customers import ensure_customer
from crm_common.db import check_database, contains, get_or_404, get_session, page, save
from crm_common.schemas import Limit, Offset, Page
from fastapi import Depends
from prometheus_client import REGISTRY
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .metrics import DealCollector
from .models import CLOSED, STAGES, Deal
from .schemas import DealCreate, DealOut, DealPatch, DealStats, Stage

app = create_app("deal-service", ready=check_database)
REGISTRY.register(DealCollector())
Db = Annotated[Session, Depends(get_session)]


@app.get("/deals", response_model=Page[DealOut])
def list_deals(
    db: Db,
    q: str | None = None,
    customer_id: uuid.UUID | None = None,
    stage: Stage | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
):
    query = select(Deal)
    if customer_id:
        query = query.where(Deal.customer_id == customer_id)
    if stage:
        query = query.where(Deal.stage == stage)
    if q:
        query = query.where(Deal.title.ilike(contains(q), escape="\\"))
    return page(db, query, (Deal.created_at.desc(), Deal.id), limit, offset)


@app.post("/deals", response_model=DealOut, status_code=201)
def create_deal(data: DealCreate, db: Db):
    ensure_customer(data.customer_id)
    return save(db, Deal(**data.model_dump()))


@app.get("/deals/stats", response_model=DealStats)
def deal_stats(db: Db):
    rows = db.execute(select(Deal.stage, func.count(), func.sum(Deal.value)).group_by(Deal.stage))
    found = {stage: (count, value) for stage, count, value in rows}
    by_stage = [
        {"stage": s, "count": found.get(s, (0,))[0], "value": found.get(s, (0, Decimal(0)))[1]}
        for s in STAGES
    ]
    stats = {row["stage"]: row for row in by_stage}
    active = [row for row in by_stage if row["stage"] not in CLOSED]
    closed = sum(stats[s]["count"] for s in CLOSED)
    return {
        "active": sum(row["count"] for row in active),
        "pipeline_value": sum((row["value"] for row in active), Decimal(0)),
        "won_value": stats["won"]["value"],
        "win_rate": stats["won"]["count"] / closed if closed else None,
        "by_stage": by_stage,
    }


@app.get("/deals/{id}", response_model=DealOut)
def get_deal(id: uuid.UUID, db: Db):
    return get_or_404(db, Deal, id)


@app.patch("/deals/{id}", response_model=DealOut)
def update_deal(id: uuid.UUID, data: DealPatch, db: Db):
    return save(db, get_or_404(db, Deal, id), data)


@app.delete("/deals/{id}", status_code=204)
def delete_deal(id: uuid.UUID, db: Db):
    db.delete(get_or_404(db, Deal, id))
    db.commit()
