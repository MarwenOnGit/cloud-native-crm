"""Screenshots of the running system, for the report and the slides.

uv run --with playwright==1.66.1 python scripts/screenshots.py application
uv run --with playwright==1.66.1 python scripts/screenshots.py normal|outage|release

`outage` and `release` wait until Prometheus sees the situation: stop deal-service, or start
demo-release.sh. Uses the installed Google Chrome.
"""

import sys
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

APP, GRAFANA, PROMETHEUS = (f"http://127.0.0.1:{port}" for port in (8081, 3000, 9090))
OUT = Path(__file__).resolve().parent.parent / "docs/evidence/screenshots"
SERVICES = f"{GRAFANA}/d/crm-services/crm-services?kiosk&theme=light&to=now&from=now-"
INFRASTRUCTURE = f"{GRAFANA}/d/crm-infrastructure/x?kiosk&theme=light&to=now&from=now-"


def wait_for(query: str) -> None:
    for _ in range(900):
        answer = httpx.get(f"{PROMETHEUS}/api/v1/query", params={"query": query}).json()
        if answer["data"]["result"]:
            return
        time.sleep(1)
    sys.exit(f"never happened: {query}")


def main(what: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        # One process for a page and its frames: otherwise the heatmap ignores the scale factor
        browser = playwright.chromium.launch(
            channel="chrome",
            args=[
                "--disable-features=IsolateOrigins,site-per-process",
                "--disable-site-isolation-trials",
            ],
        )

        def shot(name: str, url: str, height: int, text: str, settle: float = 2) -> None:
            page = browser.new_page(
                viewport={"width": 1440, "height": height}, device_scale_factor=1.5
            )
            page.goto(url)
            page.get_by_text(text).first.wait_for()  # fails rather than capture an error page
            page.wait_for_timeout(settle * 1000)
            page.screenshot(path=OUT / f"{name}.png")
            page.close()
            print(OUT / f"{name}.png", flush=True)

        match what:
            case "application":
                shot("app-dashboard", APP, 960, "Recent activities")
                shot("app-customers", f"{APP}/customers", 620, "Medina Office")
                shot("app-pipeline", f"{APP}/deals", 900, "Laptops & PC")
                customer = httpx.get(f"{APP}/api/customers?q=medina").json()["items"][0]["id"]
                shot("app-customer", f"{APP}/customers/{customer}", 980, "Pays the invoice")
            case "normal":
                visitors = browser.new_context()
                # Without the record of anonymous visitors, these pages leave no visit in the CRM
                visitors.route("**/api/customers*", lambda route: route.abort())
                for _ in range(3):
                    visitors.new_page().goto(f"{APP}/site.html")
                time.sleep(40)
                shot("grafana-services", SERVICES + "10m", 1340, "Shop, live", 8)
                shot("grafana-infrastructure", INFRASTRUCTURE + "10m", 1320, "PostgreSQL", 8)
            case "outage":
                wait_for('ALERTS{alertname="DealsExposed", alertstate="firing"}')
                wait_for('ALERTS{alertname="ServiceUnavailable", alertstate="firing"}')
                time.sleep(20)
                shot("app-outage", APP, 960, "Recent activities")
                shot("grafana-outage", SERVICES + "5m", 1240, "Shop, live", 8)
            case "release":
                wait_for('app:http_errors:ratio1m{app="deal-service", track="canary"} > 0.1')
                time.sleep(10)
                shot("grafana-release", SERVICES + "3m", 1340, "Shop, live", 8)
            case _:
                sys.exit(__doc__)
        browser.close()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
