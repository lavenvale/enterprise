"""Read only configured official data APIs; no interactive-site automation."""

import hashlib
import json
import re
from datetime import UTC, datetime
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .api import UnsupportedAccess
from .models import Access, PageReceipt, Source


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read(url, size=32_000_000, timeout=70):
    if urlsplit(url).scheme != "https":
        raise UnsupportedAccess("Only approved HTTPS endpoints can be pulled.")
    request = Request(
        url,
        headers={
            "User-Agent": "Lavenvale public registry research/0.1",
            "Accept": "application/json",
        },
    )
    with build_opener(NoRedirect).open(request, timeout=timeout) as response:
        body = response.read(size + 1)
    if len(body) > size:
        raise ValueError("Response exceeds size limit; lower the page size.")
    return body


def api_revision(source):
    # The portal's public dataset version marker guards against continuing on a
    # currently changing source. No marker means no snapshot claim.
    host = urlsplit(source.url).netloc
    dataset = source.url.rsplit("/", 1)[1].split(".")[0]
    try:
        meta = json.loads(read(f"https://{host}/api/views/{dataset}.json", 1_000_000))
    except HTTPError as exc:
        if exc.code not in {404, 403}:
            raise
        return None
    for key in ("rowsUpdatedAt", "dataUpdatedAt"):
        if meta.get(key):
            return str(meta[key])
    return None


def page_url(source: Source, size: int, cursor=None):
    if source.access is not Access.API or not source.fields or not source.order or not source.url:
        raise UnsupportedAccess(f"{source.title}: {source.access} route only.")
    if not 1 <= size <= 50000:
        raise ValueError("Page size must be between 1 and 50,000.")
    select = list(dict.fromkeys(source.fields.values()))
    params = {"$select": ",".join(select), "$limit": size, "$order": source.order}
    if source.grouped:
        params["$group"] = params["$select"]
        params["$order"] = ",".join([source.order, *[f for f in select if f != source.order]])
        params["$offset"] = int(cursor or 0)
    else:
        params["$where"] = f"{source.order} IS NOT NULL"
        if cursor is not None:
            if not re.fullmatch(r"[A-Za-z0-9_.:~-]{1,100}", str(cursor)):
                raise ValueError("Invalid source keyset cursor.")
            if source.numeric_key and not str(cursor).isdigit():
                raise ValueError("Numeric cursor is not an integer.")
            quoted = str(cursor) if source.numeric_key else f"'{cursor}'"
            params["$where"] += f" AND {source.order} > {quoted}"
    return source.url + "?" + urlencode(params)


def fetch_page(source, size, version, cursor=None):
    url = page_url(source, size, cursor)
    body = read(url)
    rows = json.loads(body)
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError("Expected an array of business records.")
    next_key = None
    if len(rows) >= size:
        next_key = str(int(cursor or 0) + len(rows)) if source.grouped else str(rows[-1][source.order])
        if next_key == cursor:
            raise ValueError("Source paging key did not advance.")
    return rows, PageReceipt(
        endpoint=url,
        fetched_at=datetime.now(UTC),
        sha256=hashlib.sha256(body).hexdigest(),
        source_rows=len(rows),
        source_revision=version,
        continuation=next_key,
        status="page" if next_key else "exhausted",
    )
