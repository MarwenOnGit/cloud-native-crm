"""Applies the change of the demonstration to the installed deal-service."""

import sys
from pathlib import Path

import deal_service.main

BEFORE = "    return page(db, query, (Deal.created_at.desc(), Deal.id), limit, offset)\n"
AFTER = {
    "0": """    result = page(db, query, (Deal.created_at.desc(), Deal.id), limit, offset)
    # New in 0.2: the deals that close soon come first
    result["items"].sort(key=lambda deal: (deal.expected_close_date - date.today()).days)
    return result
""",
    "1": """    # New in 0.2: the deals that close soon come first, those without a date last
    order = (Deal.expected_close_date.asc().nulls_last(), Deal.id)
    return page(db, query, order, limit, offset)
""",
}[sys.argv[1]]

file = Path(deal_service.main.__file__)
source = file.read_text()
if source.count(BEFORE) != 1:
    sys.exit("deal-service has changed: update demo/releases/change.py")
file.write_text("from datetime import date\n" + source.replace(BEFORE, AFTER))
