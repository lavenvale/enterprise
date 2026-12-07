"""Extract restrained native leads. Do not equate a fact with coverage."""

import json
from datetime import date
from urllib.parse import urlsplit

FORMATION = frozenset({"formation", "formed", "founded", "incorporated", "incorporation", "issuer-formation"})
MOVEMENT = frozenset({"acquisition", "merger", "reorganization", "spin-off", "divestiture", "trust-divestiture"})


def valid_fact(day, ref):
    try:
        return bool(date.fromisoformat(day)) and urlsplit(ref).scheme == "https" and bool(urlsplit(ref).hostname)
    except (ValueError, TypeError, AttributeError):
        return False


def history_leads(raw):
    try:
        events = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return
    for item in events if isinstance(events, list) else ():
        if isinstance(item, list) and len(item) == 3:
            day, kind, ref = item
            if isinstance(kind, str) and kind in FORMATION and valid_fact(day, ref):
                yield "formation", day, ref


def transaction_lead(values):
    day, ref, kind = values.get("date"), values.get("source_url"), values.get("kind")
    return ("transactions", day, ref) if kind in MOVEMENT and valid_fact(day, ref) else None
