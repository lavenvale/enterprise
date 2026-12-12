"""Collect evidence from one explicitly selected Louisiana SOS newsletter."""

import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

CATALOG_URL = "https://coraweb.sos.la.gov/Documents/NewCorpNewsletters.aspx"
ISSUE_BASE = "https://corafiles.sos.la.gov/NewCorpNewsletters/"
ISSUE_LINK = re.compile(re.escape(ISSUE_BASE) + r"NewCorp_([0-9]{8})\.txt")
DATE = r"[0-9]{1,2}/[0-9]{1,2}/[0-9]{4}"
ROW = re.compile(rf"^\s*([0-9]{{8}}[A-Z])\s+({DATE})\s+.+?\s{{3,}}\S.*$")
ROW_LIKE = re.compile(r"^\s*[0-9]{8}[A-Z]\b")
SECTIONS = {"Domestic Charters:": "domestic", "Foreign Charters:": "foreign"}
LIMIT = 2_000_000
# These two delayed releases were reviewed against the original issue headers.
DELAYED_RELEASES = {
    (date(2020, 8, 31), date(2020, 8, 18), date(2020, 8, 25)),
    (date(2020, 8, 3), date(2020, 7, 21), date(2020, 7, 28)),
}


class _IssueLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links: set[str] = set()

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href") or ""
            if ISSUE_LINK.fullmatch(href):
                self.links.add(href)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _bounded(stream) -> bytes:
    payload = stream.read(LIMIT + 1)
    if len(payload) > LIMIT:
        raise ValueError("Newsletter input exceeds its size limit.")
    return payload


def issue_date_from_catalog(catalog: bytes, issue_url: str, catalog_year: int) -> date:
    """Validate an exact publisher link; never generate links for missing issues."""
    matched = ISSUE_LINK.fullmatch(issue_url)
    if not matched or len(catalog) > LIMIT:
        raise ValueError("Invalid newsletter issue URL or catalog size.")
    parser = _IssueLinks()
    parser.feed(catalog.decode("utf-8", errors="replace"))
    parser.close()
    if issue_url not in parser.links:
        raise ValueError("Issue is not linked in the supplied official catalog page.")
    issued = date.fromisoformat(matched[1])
    if issued.year != catalog_year:
        raise ValueError("Newsletter issue date does not match the supplied catalog year.")
    return issued


def _day(value: str) -> date:
    return datetime.strptime(value, "%m/%d/%Y").date()


def project_issue(raw: bytes, issue_date: date, issue_url: str) -> dict[str, object]:
    """Project source IDs, stated filing dates and charter headings, not ownership or companies."""
    if len(raw) > LIMIT:
        raise ValueError("Newsletter input exceeds its size limit.")
    # Undefined CP1252 bytes may occur in discarded columns, but not in structural fields.
    lines = raw.decode("cp1252", errors="surrogateescape").splitlines()
    if not lines or not lines[0].lstrip().startswith("New Domestic Filings:") or _invalid_bytes(lines[0]):
        raise ValueError("Unrecognized newsletter header.")
    dates = re.findall(DATE, lines[0])
    if len(dates) != 2:
        raise ValueError("Newsletter does not state a report interval.")
    start, end = map(_day, dates)
    if not start <= end <= issue_date or (end - start).days > 8:
        raise ValueError("Publisher report boundaries outside contract.")
    if (issue_date - end).days > 4 and (issue_date, start, end) not in DELAYED_RELEASES:
        raise ValueError("Report is stale for this issue date.")
    seen: set[str] = set()
    section = None
    rows = []
    for line in lines[1:]:
        if line.strip() in SECTIONS:
            section = SECTIONS[line.strip()]
        elif (matched := ROW.fullmatch(line)) is not None:
            identifier, stamp = matched.groups()
            filed_on = _day(stamp)
            if section is None or identifier in seen or not start <= filed_on <= end:
                raise ValueError("Unclassified, duplicate, or out-of-window filing ID.")
            seen.add(identifier)
            rows.append({"registry_identifier": identifier, "filed_on": filed_on.isoformat(), "charter_class": section})
        elif _invalid_bytes(line) or ROW_LIKE.match(line):
            raise ValueError("Unrecognized filing row.")
    if not rows:
        raise ValueError("Newsletter contains no recognized filing rows.")
    return {
        "state": "LA",
        "source_key": "new-corporation-newsletters",
        "observed_scope": "newsletter_issue",
        "issue_url": issue_url,
        "issue_date": issue_date.isoformat(),
        "stated_report_start": start.isoformat(),
        "stated_report_end": end.isoformat(),
        "issue_sha256": hashlib.sha256(raw).hexdigest(),
        "issue_bytes": len(raw),
        "row_count": len(rows),
        "class_counts": dict(Counter(row["charter_class"] for row in rows)),
        "filings": rows,
    }


def build_receipt(catalog: bytes, raw: bytes, issue_url: str, catalog_year: int) -> dict[str, object]:
    issue_date = issue_date_from_catalog(catalog, issue_url, catalog_year)
    return _receipt_with_catalog(catalog, raw, issue_date, issue_url, catalog_year)


def _receipt_with_catalog(catalog: bytes, raw: bytes, issue_date: date, issue_url: str, catalog_year: int) -> dict[str, object]:
    receipt = project_issue(raw, issue_date, issue_url)
    receipt.update(
        catalog_year=catalog_year,
        catalog_url=f"{CATALOG_URL}?yr={catalog_year}",
        catalog_sha256=hashlib.sha256(catalog).hexdigest(),
    )
    return receipt


def _invalid_bytes(line: str) -> bool:
    return any(0xDC80 <= ord(char) <= 0xDCFF for char in line)


def _get_issue(issue_url: str) -> bytes:
    with build_opener(_NoRedirect).open(Request(issue_url, headers={"Accept": "text/plain"}), timeout=16) as response:
        if response.status != 200 or response.geturl() != issue_url or response.headers.get_content_type() != "text/plain":
            raise ValueError("Publisher response differs from the newsletter contract.")
        return _bounded(response)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog-html", type=Path, required=True, help="Locally saved official year listing.")
    parser.add_argument("--catalog-year", type=int, required=True, help="Year of the official listing saved to --catalog-html.")
    parser.add_argument("--issue-url", required=True, help="Exact linked NewCorp text file.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--issue-text", type=Path, help="Already saved official issue (offline).")
    mode.add_argument("--fetch", action="store_true", help="GET this one issue, without retries or redirects.")
    args = parser.parse_args()
    try:
        with args.catalog_html.open("rb") as catalog_file:
            catalog = _bounded(catalog_file)
        issue_date = issue_date_from_catalog(catalog, args.issue_url, args.catalog_year)
        if args.issue_text is not None:
            with args.issue_text.open("rb") as issue_file:
                raw = _bounded(issue_file)
        else:
            raw = _get_issue(args.issue_url)
        receipt = _receipt_with_catalog(catalog, raw, issue_date, args.issue_url, args.catalog_year)
    except HTTPError as error:
        retry = error.headers.get("Retry-After")
        parser.exit(1, f"Publisher HTTP {error.code}; stopped. Retry-After: {retry!r}\n")
    except (OSError, ValueError) as error:
        parser.exit(1, f"Newsletter collection stopped: {error}\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
