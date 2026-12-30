"""Simulated visitors: browse the showcase website in a real browser, some fill in the contact form.

uv run --all-packages --with playwright==1.66.1 python scripts/bots.py [url] [visitors]

Uses the installed Google Chrome. The behaviour is random: it tests the link between the website and
the CRM, and says nothing about real customers or campaigns.
"""

import random
import sys
from collections import Counter

import httpx
from playwright.sync_api import sync_playwright

CAMPAIGNS = ["facebook", "google-ads", "newsletter"]
SECTIONS = ["licences", "migration", "formation"]


def activities(url: str) -> int:
    return httpx.get(f"{url}/api/activities?limit=1").raise_for_status().json()["total"]


def main(url: str = "http://127.0.0.1:8080", visitors: str = "10") -> None:
    pick = random.Random()  # noqa: S311
    visits, leads = Counter(), Counter()
    before = activities(url)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome")
        for number in range(1, int(visitors) + 1):
            campaign = pick.choice(CAMPAIGNS)
            visits[campaign] += 1
            context = browser.new_context()  # a new visitor: empty storage
            page = context.new_page()
            page.goto(f"{url}/site.html?utm_campaign={campaign}")
            if pick.random() < 0.5:
                page.get_by_role("link", name="Demander une démonstration").click()
            for section in pick.sample(SECTIONS, 2):
                page.evaluate("id => document.getElementById(id).scrollIntoView()", section)
                text = page.locator(f"#{section} {pick.choice(['h2', 'p'])}")
                for _ in range(pick.randrange(3)):
                    spot = {"x": pick.randrange(10, 250), "y": pick.randrange(5, 20)}
                    text.click(position=spot)
                page.wait_for_timeout(pick.randrange(1000, 4000))
            if pick.random() < 0.5:
                page.get_by_label("Entreprise").fill(f"Simulated visitor {number}")
                page.get_by_label("E-mail").fill(f"visitor{number}@website.example")
                page.get_by_role("button", name="Envoyer").click()
                # Fails when the CRM did not accept the lead
                page.get_by_text("Merci, votre demande est enregistrée.").wait_for()
                leads[campaign] += 1
            context.close()
        browser.close()
    received = activities(url) - before
    if received != leads.total():
        sys.exit(f"FAIL {leads.total()} forms sent, {received} received by the CRM")
    for campaign in CAMPAIGNS:
        print(f"{campaign}: {visits[campaign]} simulated visits, {leads[campaign]} leads")


if __name__ == "__main__":
    main(*sys.argv[1:])
