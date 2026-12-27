"""The demo's sample stock sheet. One copy is stored per company.

Nothing here orders stock or leaves the server.
"""

from __future__ import annotations

import json

STAMP = "Practice"
SHEET = "Practice stock sheet"
ROWS = (
    {
        "kind": "inventory",
        "item_name": "Rye flour",
        "quantity_on_hand": "1",
        "quantity_on_order": "0",
        "reorder_point": "6",
        "supplier": "Mill Co",
        "file": SHEET,
        "location": "Back",
        "source_row": "2",
    },
    {
        "kind": "inventory",
        "item_name": "Salt",
        "quantity_on_hand": "20",
        "quantity_on_order": "0",
        "reorder_point": "4",
        "supplier": "Mill Co",
        "file": SHEET,
        "location": "Back",
        "source_row": "3",
    },
)
BODY = json.dumps({"sheet": SHEET, "rows": list(ROWS)}, separators=(",", ":"))


def read(stored: dict) -> dict:
    """The stored sheet. The stamp is the column on that row."""
    try:
        raw = json.loads(str(stored.get("body") or ""))
    except json.JSONDecodeError:
        raw = {}
    rows = raw.get("rows") if isinstance(raw, dict) else None
    sheet = raw.get("sheet") if isinstance(raw, dict) else ""
    return {
        "ok": isinstance(rows, list),
        "stamp": str(stored.get("stamp") or ""),
        "sheet": str(sheet or ""),
        "rows": rows if isinstance(rows, list) else [],
        "published": False,
    }
