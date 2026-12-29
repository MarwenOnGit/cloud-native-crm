import uuid
from typing import Annotated

from crm_common.app import create_app
from crm_common.customers import ensure_customer
from crm_common.db import check_database, contains, get_or_404, get_session, page, save
from crm_common.schemas import Limit, Offset, Page
from fastapi import Depends
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .models import Contact
from .schemas import ContactCreate, ContactOut, ContactPatch

app = create_app("contact-service", ready=check_database)
Db = Annotated[Session, Depends(get_session)]


@app.get("/contacts", response_model=Page[ContactOut])
def list_contacts(
    db: Db,
    q: str | None = None,
    customer_id: uuid.UUID | None = None,
    limit: Limit = 50,
    offset: Offset = 0,
):
    query = select(Contact)
    if customer_id:
        query = query.where(Contact.customer_id == customer_id)
    if q:
        full_name = Contact.first_name + " " + Contact.last_name
        fields = (full_name, Contact.email, Contact.job_title)
        query = query.where(or_(*(f.ilike(contains(q), escape="\\") for f in fields)))
    return page(db, query, (Contact.last_name, Contact.first_name, Contact.id), limit, offset)


@app.post("/contacts", response_model=ContactOut, status_code=201)
def create_contact(data: ContactCreate, db: Db):
    ensure_customer(data.customer_id)
    return save(db, Contact(**data.model_dump()))


@app.get("/contacts/{id}", response_model=ContactOut)
def get_contact(id: uuid.UUID, db: Db):
    return get_or_404(db, Contact, id)


@app.patch("/contacts/{id}", response_model=ContactOut)
def update_contact(id: uuid.UUID, data: ContactPatch, db: Db):
    return save(db, get_or_404(db, Contact, id), data)


@app.delete("/contacts/{id}", status_code=204)
def delete_contact(id: uuid.UUID, db: Db):
    db.delete(get_or_404(db, Contact, id))
    db.commit()
