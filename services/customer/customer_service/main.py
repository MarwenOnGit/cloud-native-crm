import uuid
from datetime import UTC, datetime
from typing import Annotated

from crm_common.app import create_app
from crm_common.db import check_database, contains, get_or_404, get_session, page, save
from crm_common.schemas import Limit, Offset, Page
from fastapi import Depends, HTTPException, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from .models import STATUSES, Customer
from .schemas import CustomerCreate, CustomerOut, CustomerPatch, CustomerStats, Status

app = create_app("customer-service", ready=check_database)
Db = Annotated[Session, Depends(get_session)]


@app.get("/customers", response_model=Page[CustomerOut])
def list_customers(
    db: Db,
    id: Annotated[list[uuid.UUID] | None, Query(max_length=200)] = None,
    q: str | None = None,
    status: Status | None = None,
    include_archived: bool = False,
    limit: Limit = 50,
    offset: Offset = 0,
):
    query = select(Customer)
    if not include_archived:
        query = query.where(Customer.archived_at.is_(None))
    if id:
        query = query.where(Customer.id.in_(id))
    if status:
        query = query.where(Customer.status == status)
    if q:
        fields = (Customer.name, Customer.email, Customer.industry, Customer.city)
        query = query.where(or_(*(f.ilike(contains(q), escape="\\") for f in fields)))
    return page(db, query, (Customer.name, Customer.id), limit, offset)


@app.post("/customers", response_model=CustomerOut, status_code=201)
def create_customer(data: CustomerCreate, db: Db):
    return save(db, Customer(**data.model_dump()))


@app.get("/customers/stats", response_model=CustomerStats)
def customer_stats(db: Db):
    rows = db.execute(
        select(Customer.status, func.count())
        .where(Customer.archived_at.is_(None))
        .group_by(Customer.status)
    )
    counts = dict.fromkeys(STATUSES, 0) | dict(rows.tuples().all())
    return {"total": sum(counts.values()), "by_status": counts}


@app.get("/customers/{id}", response_model=CustomerOut)
def get_customer(id: uuid.UUID, db: Db):
    return get_or_404(db, Customer, id)


@app.patch("/customers/{id}", response_model=CustomerOut)
def update_customer(id: uuid.UUID, data: CustomerPatch, db: Db):
    customer = get_or_404(db, Customer, id)
    if customer.archived_at:
        raise HTTPException(409, "Customer is archived")
    return save(db, customer, data)


@app.delete("/customers/{id}", status_code=204)
def archive_customer(id: uuid.UUID, db: Db):
    customer = get_or_404(db, Customer, id)
    if not customer.archived_at:
        customer.archived_at = datetime.now(UTC)
        save(db, customer)
