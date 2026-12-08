"""Parse Retry-After for approved read-only collection requests."""

import re
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime

MANUAL_HOLD = datetime.max.replace(tzinfo=UTC)


def _header_date(value, now):
    if not isinstance(value, str):
        return None
    value = value.strip(" \t")
    if re.fullmatch("[0-9]+", value):
        digits = value.lstrip("0") or "0"
        # A syntactically valid delay must never fall back to an early retry.
        if len(digits) > 12:
            return MANUAL_HOLD
        try:
            return now + timedelta(seconds=int(digits))
        except OverflowError:
            return MANUAL_HOLD
    try:
        date = parsedate_to_datetime(value)
    except (ValueError, OverflowError, TypeError):
        return None
    return date if date.tzinfo else date.replace(tzinfo=UTC)


def retry_at(error, now, attempts):
    delay = timedelta(minutes=min(360, 15 * 2 ** min(5, max(0, attempts - 1))))
    fallback = now + delay
    headers = getattr(error, "headers", None)
    if not headers:
        return fallback
    if hasattr(headers, "get_all"):
        values = headers.get_all("Retry-After", [])
    else:
        values = [value for name, value in headers.items() if name.lower() == "retry-after"]
    dates = (t for value in values if (t := _header_date(value, now)) is not None)
    return max(fallback, max(dates, default=fallback))
