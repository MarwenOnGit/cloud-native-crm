"""Add fictional demo data through the gateway.

uv run python scripts/seed.py [http://127.0.0.1:8000]
"""

import random
import sys
from datetime import UTC, date, datetime, timedelta

import httpx

CUSTOMERS = [
    ("Medina Textiles", "Manufacturing", "Sfax", "active"),
    ("Carthage Logistics", "Transport", "Tunis", "active"),
    ("Oasis Agritech", "Agriculture", "Tozeur", "active"),
    ("Jasmin Hotels", "Tourism", "Hammamet", "active"),
    ("Sahel Pharma", "Healthcare", "Sousse", "lead"),
    ("Cap Bon Foods", "Food", "Nabeul", "lead"),
    ("Zaghouan Water", "Utilities", "Zaghouan", "lead"),
    ("Djerba Ceramics", "Manufacturing", "Djerba", "inactive"),
]
PEOPLE = ["Amira Selmi", "Youssef Khelifi", "Nour Mansour", "Karim Haddad", "Ines Ferjani"]
JOBS = ["Director", "Purchasing manager", "IT manager", "Accountant"]
DEALS = ["CRM licences", "Support contract", "Data migration", "Staff training"]
STAGES = ["lead", "qualified", "proposal", "negotiation", "won", "won", "lost"]
SUBJECTS = {
    "call": "Discovery call",
    "email": "Quotation email",
    "meeting": "Product demonstration",
    "task": "Prepare the contract",
}


def main(base_url: str) -> None:
    pick = random.Random(7)  # noqa: S311  same demo data every time
    now = datetime.now(UTC).replace(hour=8, minute=0, second=0, microsecond=0)
    with httpx.Client(base_url=base_url, timeout=10) as api:

        def post(resource, **body):
            response = api.post(f"/api/{resource}", json=body)
            response.raise_for_status()
            return response.json()

        listed = api.get("/api/customers", params={"q": CUSTOMERS[0][0]})
        listed.raise_for_status()
        if listed.json()["total"]:
            sys.exit("Demo data is already there; nothing was added.")

        for name, industry, city, status in CUSTOMERS:
            domain = name.lower().replace(" ", "-") + ".example"
            customer = post(
                "customers",
                name=name,
                industry=industry,
                city=city,
                country="Tunisia",
                status=status,
                email=f"contact@{domain}",
            )["id"]
            for person in pick.sample(PEOPLE, 2):
                first, last = person.split()
                post(
                    "contacts",
                    customer_id=customer,
                    first_name=first,
                    last_name=last,
                    email=f"{first.lower()}@{domain}",
                    job_title=pick.choice(JOBS),
                )
            for title in pick.sample(DEALS, 2):
                stage = pick.choice(STAGES)
                value = pick.randrange(20, 400) * 100
                close = date.today() + timedelta(days=pick.randrange(10, 120))
                post(
                    "deals",
                    customer_id=customer,
                    title=title,
                    stage=stage,
                    value=str(value),
                    expected_close_date=None if stage == "lead" else str(close),
                )
            for kind, days in zip(pick.sample(list(SUBJECTS), 3), (-20, -3, 6), strict=True):
                post(
                    "activities",
                    customer_id=customer,
                    type=kind,
                    subject=SUBJECTS[kind],
                    status="planned" if days > 0 else "done",
                    due_at=(now + timedelta(days=days, hours=pick.randrange(8))).isoformat(),
                )
    print(f"Added {len(CUSTOMERS)} customers with contacts, deals and activities.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000")
