"""Applies the change of the demonstration to the installed deal-service."""

import sys
from pathlib import Path

import deal_service.main

BEFORE = "    return page(db, query, (Deal.created_at.desc(), Deal.id), limit, offset)\n"
KEY = {
    "0": "(deal.expected_close_date - date.today()).days",
    "1": "deal.expected_close_date or date.max",
}[sys.argv[1]]
AFTER = f"""    result = page(db, query, (Deal.created_at.desc(), Deal.id), limit, offset)
    # New in 0.2: the deals that close soon come first
    result["items"] = sorted(result["items"], key=lambda deal: {KEY})
    return result
"""

file = Path(deal_service.main.__file__)
source = file.read_text()
if source.count(BEFORE) != 1:
    sys.exit("deal-service has changed: update demo/releases/change.py")
file.write_text("from datetime import date\n" + source.replace(BEFORE, AFTER))
