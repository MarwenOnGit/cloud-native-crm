"""Simulated visitors: browse the demonstration shop in a real browser, and some order.

uv run --all-packages --with playwright==1.66.1 python scripts/bots.py [url] [visitors]

Uses the installed Google Chrome. Tastes are drawn at random at each run: this fills the Marketing
page and tests the link between the shop and the CRM, and says nothing about real customers.
"""

import random
import sys
from collections import Counter

import httpx
from playwright.sync_api import sync_playwright

CAMPAIGNS = ["facebook", "google-ads", "newsletter"]
PRODUCTS = 26  # cards with an "Add to cart" button


def activities(url: str) -> int:
    return httpx.get(f"{url}/api/activities?limit=1").raise_for_status().json()["total"]


def main(url: str = "http://127.0.0.1:8080", visitors: str = "30") -> None:
    pick = random.Random()  # noqa: S311
    interest = [pick.uniform(0.2, 3) for _ in range(PRODUCTS)]
    appeal = [pick.uniform(0.05, 0.6) for _ in range(PRODUCTS)]  # from looking to buying
    visits, orders = Counter(), Counter()
    before = activities(url)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        for number in range(1, int(visitors) + 1):
            campaign = pick.choice(CAMPAIGNS)
            visits[campaign] += 1
            context = browser.new_context()  # a new visitor: empty storage
            page = context.new_page()
            page.goto(f"{url}/site.html?utm_campaign={campaign}", wait_until="networkidle")
            bought = False
            for product in pick.choices(range(PRODUCTS), interest, k=pick.randrange(2, 6)):
                card = page.locator("[data-product]:has(button)").nth(product)
                box = card.bounding_box()
                spot = {
                    "x": box["width"] * pick.uniform(0.1, 0.9),
                    "y": box["height"] * pick.uniform(0.1, 0.45),
                }
                card.click(position=spot)
                page.wait_for_timeout(pick.randrange(200, 600))
                if pick.random() < appeal[product]:
                    card.get_by_role("button").click()
                    bought = True
            if bought and pick.random() < 0.8:
                page.locator("form").get_by_label("Name").fill(f"Simulated visitor {number}")
                page.locator("form").get_by_label("Email").fill(f"visitor{number}@website.example")
                page.get_by_role("button", name="Order", exact=True).click()
                # Fails when the CRM did not accept the order
                page.get_by_text("Thank you, your order is recorded.").wait_for()
                orders[campaign] += 1
            page.goto("about:blank")  # leaves the shop: a visit without order is sent now
            page.wait_for_timeout(200)
            context.close()
        browser.close()
    received = activities(url) - before
    if received != visits.total():
        sys.exit(f"FAIL {visits.total()} visits, {received} received by the CRM")
    for campaign in CAMPAIGNS:
        print(f"{campaign}: {visits[campaign]} simulated visits, {orders[campaign]} orders")


if __name__ == "__main__":
    main(*sys.argv[1:])
