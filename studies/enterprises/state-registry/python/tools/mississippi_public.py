"""Fetch and validate one bounded Mississippi Business Reports Excel export."""

import argparse
import csv
import json
import os
import re
import tempfile
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile, is_zipfile

from gvmt_registry import get_adapter
from gvmt_registry.ingest import ingest_csv
from gvmt_registry.store import Store
from mississippi_full import FIELDS, PUBLIC_REPORT_LIMIT, file_sha256, normalize, parse_date

REPORT = "https://corp.sos.ms.gov/corpreporting/Corp/BusinessSearch3"
HOST = urlsplit(REPORT).hostname
MAX_BYTES = 256 * 1024 * 1024
MAX_XLSX_BYTES = 1024 * 1024 * 1024
XLS_MAGIC = bytes.fromhex("d0cf11e0a1b11ae1")


def workbook_rows(path):
    """Yield physical sheets and the scalar cells in each row."""
    if not 0 < path.stat().st_size <= MAX_BYTES:
        raise ValueError("Workbook is empty or exceeds the size limit.")
    if is_zipfile(path):
        from openpyxl import load_workbook

        with ZipFile(path) as archive:
            members = archive.infolist()
            if len(members) > 512 or sum(x.file_size for x in members) > MAX_XLSX_BYTES:
                raise ValueError("Workbook exceeds archive limits.")
            if "xl/workbook.xml" not in archive.namelist():
                raise ValueError("ZIP is not an Excel workbook.")
        with path.open("rb") as stream:
            book = load_workbook(stream, read_only=True, data_only=False, keep_links=False)
            try:
                for sheet in book.worksheets:
                    # Avoid silently losing data if the publisher emits an inaccurate dimension.
                    sheet.reset_dimensions()
                    yield (tuple(cell.value for cell in row) for row in sheet.iter_rows(max_col=64))
            finally:
                book.close()
        return
    with path.open("rb") as stream:
        if stream.read(len(XLS_MAGIC)) != XLS_MAGIC:
            raise ValueError("Expected an XLSX or XLS workbook, not an HTML/error response.")
    import xlrd

    with xlrd.open_workbook(path, on_demand=True) as book:
        for index in range(book.nsheets):
            sheet = book.sheet_by_index(index)

            def rows():
                for row_no in range(sheet.nrows):
                    cells = sheet.row_slice(row_no, 0, 64)
                    yield tuple(
                        xlrd.xldate_as_datetime(cell.value, book.datemode) if cell.ctype == xlrd.XL_CELL_DATE else cell.value
                        for cell in cells
                    )

            yield rows()
            book.unload_sheet(index)


def resolve_headers(line):
    labels = [normalize(str(value or "")) for value in line]
    mapping = {}
    for field, aliases in FIELDS.items():
        indexes = [i for i, label in enumerate(labels) if label in aliases | {normalize(field)}]
        if len(indexes) != 1:
            raise ValueError(f"Missing or ambiguous {field} column.")
        mapping[field] = indexes[0]
    return mapping


def scalar(value):
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float):
        if not value.is_integer():
            raise ValueError("Unexpected fractional cell.")
        return str(int(value))
    return str(value).strip()


def parse_report_date(value):
    """Accept the export's textual midnight timestamp as a calendar date."""
    try:
        return parse_date(value)
    except ValueError:
        return datetime.strptime(value, "%m/%d/%Y %I:%M:%S %p").date().isoformat()


def project(workbook, output, expected_day=None):
    count = 0
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, FIELDS, lineterminator="\n")
        writer.writeheader()
        for sheet in workbook_rows(workbook):
            columns = None
            for i, line in enumerate(sheet, 1):
                if all(value in ("", None) for value in line):
                    continue
                if columns is None:
                    columns = resolve_headers(line)
                    continue
                clean = {key: scalar(line[index]) if index < len(line) else "" for key, index in columns.items()}
                if not re.fullmatch(r"[0-9]{1,12}", clean["business_id"]) or not clean["legal_name"]:
                    raise ValueError(f"Missing or invalid business ID or name at worksheet row {i}.")
                if any(value.startswith("=") for value in clean.values()):
                    raise ValueError(f"Formula in a projected field at worksheet row {i}.")
                clean["reported_formation_on"] = parse_report_date(clean["reported_formation_on"])
                if expected_day and clean["reported_formation_on"] != expected_day.isoformat():
                    raise ValueError(f"Record falls outside the diagnostic date at worksheet row {i}.")
                count += 1
                if count > PUBLIC_REPORT_LIMIT:
                    raise ValueError("Workbook exceeds the publisher's public export cap.")
                writer.writerow(clean)
    if not count:
        raise ValueError("No business records found in the workbook.")
    return count


class PublisherStop(ValueError):
    """A response from the official URL stopped the current collection."""

    def __init__(self, status, retry_after=None, *, now=None):
        self.status = status
        self.retryable = status == 429 or 500 <= status <= 599
        current = now or datetime.now(UTC)
        self.not_before = None
        if self.retryable:
            parsed = current + timedelta(days=1)
            if retry_after:
                try:
                    candidate = (
                        current + timedelta(seconds=int(retry_after))
                        if re.fullmatch(r"[0-9]+", retry_after)
                        else parsedate_to_datetime(retry_after)
                    )
                    if candidate.tzinfo is None:
                        candidate = candidate.replace(tzinfo=UTC)
                    parsed = max(current, candidate)
                except (TypeError, ValueError, OverflowError):
                    pass
            self.not_before = parsed.astimezone(UTC).isoformat()
        decision = "retry later" if self.retryable else "stop"
        super().__init__(f"Mississippi responded HTTP {status}; {decision}.")

    def evidence(self):
        return {
            "source": REPORT,
            "status": "retry" if self.retryable else "stopped",
            "http_status": self.status,
            "retry_not_before_utc": self.not_before,
        }


def apply_formation_date(page, day):
    """Select the site's single-day filter and verify its displayed total."""
    page.wait_for_function(
        r"""() => /of [\d,]+ items/.test(document.querySelector('#PublicSearch .k-pager-info')?.textContent ?? '')""",
        timeout=25_000,
    )
    page.locator(".k-loading-mask:visible").first.wait_for(state="hidden", timeout=15_000)
    pager = page.locator("#PublicSearch .k-pager-info")
    prior = pager.inner_text(timeout=8_000)
    header = page.get_by_role("columnheader").filter(has_text="Formation Date")
    header.locator("a.k-grid-filter").click(timeout=12_000)
    panel = page.locator(".k-filter-menu:visible")
    if not panel.get_by_role("listbox").first.inner_text(timeout=8_000).strip().startswith("Is equal to"):
        raise ValueError("The formation-date filter does not default to equality.")
    field = panel.get_by_role("combobox").first
    field.fill(day.strftime("%m/%d/%Y"))
    with page.expect_response(
        lambda response: (
            urlsplit(response.url).hostname == HOST
            and urlsplit(response.url).path.endswith("/Dataset/PublicSearch")
            and response.request.method == "POST"
        ),
        timeout=20_000,
    ) as pending:
        button = panel.get_by_role("button", name="Filter", exact=True)
        button.wait_for(state="visible", timeout=10_000)
        button.press("Enter", timeout=10_000)
    if not pending.value.ok:
        raise PublisherStop(pending.value.status, pending.value.headers.get("retry-after"))
    try:
        page.wait_for_function(
            r"""prior => {
                const text = document.querySelector('#PublicSearch .k-pager-info')?.textContent?.trim();
                return text && text !== prior.trim() && (/of [\d,]+ items/.test(text) || /no items/i.test(text));
            }""",
            arg=prior,
            timeout=12_000,
        )
    except Exception as exc:
        raise ValueError("The report did not confirm an updated result total after the date filter.") from exc
    label = pager.inner_text(timeout=8_000)
    if "no items" in label.casefold():
        raise ValueError("Mississippi reported no matches; no export was requested.")
    match = re.search(r"of ([\d,]+) items", label)
    if not match or not 1 <= (count := int(match[1].replace(",", ""))):
        raise ValueError("The single-day export requires a verified positive total.")
    print(f"Formation date {day.isoformat()}: {count} matches. Requesting one filtered workbook.", flush=True)
    return count


def download(workbook, timeout, executable, proxy, day=None):
    """Use the published UI once; no login or cap splitting."""
    from playwright.sync_api import Error, sync_playwright

    def safe(url):
        parsed = urlsplit(url)
        return parsed.scheme == "https" and parsed.hostname == HOST and not parsed.username and not parsed.password

    statuses = []
    publisher_total = None
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, proxy={"server": proxy} if proxy else None)
        try:
            page = browser.new_page(accept_downloads=True, viewport={"width": 1920, "height": 1080})

            def record(response):
                if safe(response.url) and urlsplit(response.url).path.endswith("/ExportPublicSearch"):
                    statuses.append(response.status)

            page.on("response", record)
            response = page.goto(REPORT, wait_until="domcontentloaded", timeout=30_000)
            if not response or not safe(page.url):
                raise ValueError("The official public report did not load.")
            if not response.ok:
                raise PublisherStop(response.status, response.headers.get("retry-after"))
            page.get_by_role("heading", name="Mississippi Business Reports", exact=True).wait_for(timeout=12_000)
            if day is not None:
                publisher_total = apply_formation_date(page, day)
            with page.expect_download(timeout=timeout * 1_000) as pending:
                with page.expect_response(
                    lambda response: safe(response.url) and urlsplit(response.url).path.endswith("/ExportPublicSearch"),
                    timeout=timeout * 1_000,
                ) as generation:
                    page.get_by_role("link", name="Export To Excel", exact=True).click(timeout=12_000)
                generated = generation.value
                if not generated.ok:
                    # Raising here cancels the waiter; an HTTP error cannot generate a workbook.
                    raise PublisherStop(generated.status, generated.headers.get("retry-after"))
            result = pending.value
            target = urlsplit(result.url)
            if not safe(result.url) and not (target.scheme == "blob" and safe(target.path)):
                raise ValueError("The workbook download did not come from Mississippi Business Reports.")
            result.save_as(workbook)
        except Error as exc:
            detail = f" (export HTTP {statuses[-1]})" if statuses else ""
            raise ValueError(f"No completed official workbook{detail}: {str(exc).splitlines()[0]}") from exc
        finally:
            browser.close()
    return statuses, publisher_total


def capture(output, *, existing=None, timeout=150, executable=None, proxy=None, day=None):
    """Write a sanitized SQLite ledger and receipt only after output reconciliation."""
    if output.exists():
        raise ValueError("Choose a new snapshot directory.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        tmp = Path(temporary)
        workbook = existing or tmp / "source.xls"
        statuses, publisher_total = download(workbook, timeout, executable, proxy, day=day) if existing is None else ([], None)
        raw_sha = file_sha256(workbook)
        projected = tmp / "projected.csv"
        rows = project(workbook, projected, day)
        if day and publisher_total is not None and rows != min(publisher_total, PUBLIC_REPORT_LIMIT):
            raise ValueError(f"Diagnostic workbook does not reconcile: {rows} rows, {publisher_total} reported.")
        if file_sha256(workbook) != raw_sha:
            raise ValueError("Workbook changed while being read.")
        stage = tmp / "snapshot"
        stage.mkdir(mode=0o700)
        adapter = get_adapter("MS")
        ledger = Store.sqlite(stage / "registry.sqlite")
        try:
            imported = ingest_csv(ledger, adapter, adapter.source("public-capped"), projected)
            count = ledger.counts()["registry_record"]
            if (
                not imported["done"]
                or rows != count
                or imported["accepted"] != rows
                or imported["rejected"] != 0
                or ledger.execute("PRAGMA quick_check").fetchone()[0] != "ok"
            ):
                raise ValueError(f"Import did not reconcile: {count} unique IDs for {rows} workbook rows.")
        finally:
            ledger.connection.close()

        receipt = {
            "state": "MS",
            "source": "public-capped",
            "publisher": REPORT,
            "acquisition": "operator-supplied-workbook" if existing else "official-public-export",
            "observed_at_utc": datetime.now(UTC).isoformat(),
            "normalized_rows": count,
            "formation_date_filter": day.isoformat() if day else None,
            "publisher_filtered_count": publisher_total,
            "maximum_public_rows": PUBLIC_REPORT_LIMIT,
            "cap_reached": count == PUBLIC_REPORT_LIMIT,
            "full_registry": False,
            "workbook_sha256": raw_sha,
            "normalized_projection_sha256": file_sha256(projected),
            "sqlite_sha256": file_sha256(stage / "registry.sqlite"),
            "export_http_statuses": statuses,
            "accounting": "Partial public report. Deduplicate against the one-day cohort using business ID before counting.",
        }
        (stage / "evidence.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        stage.rename(output)
        return receipt


def pending_stop(path, *, now=None):
    """Return a previously recorded stop that still forbids a new request."""
    if path is None or not path.is_file():
        return None
    state = json.loads(path.read_text(encoding="utf-8"))
    if state.get("source") != REPORT:
        raise ValueError("Stop receipt does not match the Mississippi public report.")
    if state.get("status") == "stopped":
        return state
    if state.get("status") != "retry":
        raise ValueError("Unrecognized Mississippi stop receipt.")
    retry_at = datetime.fromisoformat(state["retry_not_before_utc"])
    if retry_at.tzinfo is None:
        raise ValueError("Mississippi retry time needs a time zone.")
    return state if (now or datetime.now(UTC)) < retry_at else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workbook", type=Path, help="Validate a previously acquired official report without network access")
    parser.add_argument("--formation-date", type=date.fromisoformat, help="One official date filter for a bounded diagnostic")
    parser.add_argument("--timeout", type=int, default=150)
    parser.add_argument("--chromium", help="Optional installed Chromium executable")
    parser.add_argument("--failure-receipt", type=Path, help="Write a machine-readable publisher stop or retry decision")
    args = parser.parse_args()
    if not 30 <= args.timeout <= 300:
        parser.error("timeout must be between 30 and 300 seconds")
    try:
        stop = pending_stop(args.failure_receipt) if args.workbook is None else None
        if stop:
            parser.exit(75 if stop["status"] == "retry" else 2, json.dumps(stop, indent=2) + "\n")
        receipt = capture(
            args.output,
            existing=args.workbook,
            timeout=args.timeout,
            executable=args.chromium,
            day=args.formation_date,
            proxy=os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy"),
        )
    except PublisherStop as exc:
        record = json.dumps(exc.evidence(), indent=2) + "\n"
        if args.failure_receipt:
            args.failure_receipt.parent.mkdir(parents=True, exist_ok=True)
            tmp = args.failure_receipt.with_name(args.failure_receipt.name + ".tmp")
            tmp.write_text(record, encoding="utf-8")
            tmp.replace(args.failure_receipt)
        parser.exit(75 if exc.retryable else 2, record)
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Mississippi public export: {exc}\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
