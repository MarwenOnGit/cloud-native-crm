"""Add fictional demo data through the gateway.

uv run python scripts/seed.py [http://127.0.0.1:8000]
"""

import random
import sys
from datetime import UTC, date, datetime, timedelta

import httpx

# Prices of the shop (frontend/src/products.ts), in dinars
PRICES = {
    "Laptops & PC": 340,
    "Smartphones": 240,
    "Cameras": 89,
    "Gaming set": 35,
    "Tablets": 19,
    "Soft chairs": 19,
    "Table lamps": 19,
    "Coffee maker": 19,
    "Winter coat": 12.5,
    "Jeans bag": 99,
}
TECH, HOME, CLOTHES = "Electronics", "Home and outdoor", "Clothes and wear"
# Name, interest, city, status, orders: (status in the API, {product: quantity})
CUSTOMERS = [
    (
        "Medina Office",
        TECH,
        "Tunis",
        "active",
        [("negotiation", {"Laptops & PC": 12}), ("won", {"Table lamps": 12, "Soft chairs": 12})],
    ),
    (
        "Jasmin Guesthouse",
        HOME,
        "Hammamet",
        "active",
        [("proposal", {"Soft chairs": 40, "Table lamps": 40}), ("won", {"Coffee maker": 8})],
    ),
    (
        "Sahel Photo Club",
        TECH,
        "Sousse",
        "active",
        [("qualified", {"Cameras": 15}), ("lost", {"Tablets": 4})],
    ),
    (
        "Amira Selmi",
        TECH,
        "Sfax",
        "active",
        [("won", {"Smartphones": 1}), ("lead", {"Cameras": 1})],
    ),
    ("Youssef Khelifi", TECH, "Nabeul", "active", [("won", {"Gaming set": 2})]),
    (
        "Nour Mansour",
        CLOTHES,
        "Bizerte",
        "active",
        [("lead", {"Jeans bag": 1, "Winter coat": 2}), ("won", {"Winter coat": 1})],
    ),
    ("Karim Haddad", CLOTHES, "Djerba", "inactive", [("lost", {"Jeans bag": 1})]),
    ("Ines Ferjani", HOME, "Tozeur", "lead", []),
]
PEOPLE = ["Salma Trabelsi", "Mehdi Gharbi", "Rania Ayadi", "Walid Jaziri"]
ROLES = ["Pays the invoice", "Receives the delivery"]
FOLLOW_UP = [
    ("email", "Order confirmation", -12),
    ("call", "Is the customer satisfied?", -2),
    ("task", "Send an offer on their favourite category", 6),
]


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

        for name, interest, city, status, orders in CUSTOMERS:
            domain = name.lower().replace(" ", "-") + ".example"
            customer = post(
                "customers",
                name=name,
                industry=interest,
                city=city,
                country="Tunisia",
                status=status,
                email=f"contact@{domain}",
            )["id"]
            for person, role in zip(pick.sample(PEOPLE, 2), ROLES, strict=True):
                first, last = person.split()
                post(
                    "contacts",
                    customer_id=customer,
                    first_name=first,
                    last_name=last,
                    email=f"{first.lower()}@{domain}",
                    job_title=role,
                )
            for stage, lines in orders:
                days = pick.randrange(3, 20)
                delivery = date.today() + timedelta(days=-days if stage == "won" else days)
                post(
                    "deals",
                    customer_id=customer,
                    title=", ".join(f"{product} ×{n}" for product, n in lines.items()),
                    stage=stage,
                    value=str(sum(PRICES[product] * n for product, n in lines.items())),
                    expected_close_date=None if stage in ("lead", "lost") else str(delivery),
                )
            for kind, subject, days in FOLLOW_UP if orders else FOLLOW_UP[2:]:
                post(
                    "activities",
                    customer_id=customer,
                    type=kind,
                    subject=subject,
                    status="planned" if days > 0 else "done",
                    due_at=(now + timedelta(days=days, hours=pick.randrange(8))).isoformat(),
                )
    print(f"Added {len(CUSTOMERS)} customers with contacts, orders and activities.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000")
