import uuid
from typing import Annotated

from crm_common.app import create_app
from crm_common.customers import ensure_customer
from crm_common.db import check_database, get_or_404, get_session, page, save
from crm_common.schemas import Limit, Offset, Page
from fastapi import Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Activity
from .schemas import ActivityCreate, ActivityOut, ActivityPatch, ActivityStats, Status, Type

app = create_app("activity-service", ready=check_database)
Db = Annotated[Session, Depends(get_session)]


@app.get("/activities", response_model=Page[ActivityOut])
def list_activities(
    db: Db,
    customer_id: uuid.UUID | None = None,
    status: Status | None = None,
    type: Type | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
):
    query = select(Activity)
    if customer_id:
        query = query.where(Activity.customer_id == customer_id)
    if status:
        query = query.where(Activity.status == status)
    if type:
        query = query.where(Activity.type == type)
    return page(db, query, (Activity.due_at.desc(), Activity.id), limit, offset)


@app.post("/activities", response_model=ActivityOut, status_code=201)
def create_activity(data: ActivityCreate, db: Db):
    ensure_customer(data.customer_id)
    return save(db, Activity(**data.model_dump()))


@app.get("/activities/stats", response_model=ActivityStats)
def activity_stats(db: Db):
    planned = Activity.status == "planned"
    row = db.execute(
        select(
            func.count().filter(planned).label("planned"),
            func.count().filter(planned, Activity.due_at < func.now()).label("overdue"),
            func.count().filter(Activity.status == "done").label("done"),
        )
    ).one()
    return row._asdict()


@app.get("/activities/{id}", response_model=ActivityOut)
def get_activity(id: uuid.UUID, db: Db):
    return get_or_404(db, Activity, id)


@app.patch("/activities/{id}", response_model=ActivityOut)
def update_activity(id: uuid.UUID, data: ActivityPatch, db: Db):
    return save(db, get_or_404(db, Activity, id), data)


@app.delete("/activities/{id}", status_code=204)
def delete_activity(id: uuid.UUID, db: Db):
    db.delete(get_or_404(db, Activity, id))
    db.commit()
