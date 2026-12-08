"""Fetch and validate one bounded Mississippi Business Reports Excel export."""

import argparse
import csv
import fcntl
import json
import os
import re
import shutil
import tempfile
from datetime import UTC, date, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from time import sleep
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


def project(workbook, output, expected_day=None, end=None):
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
                if not any(clean.values()):
                    continue  # Formatting-only rows have no projected business values.
                if all(normalize(clean[key]) in aliases | {normalize(key)} for key, aliases in FIELDS.items()):
                    continue  # Exact repeated header; publisher row-count reconciliation still applies.
                if not re.fullmatch(r"[0-9]{1,12}", clean["business_id"]) or not clean["legal_name"]:
                    id_type = type(line[columns["business_id"]]).__name__ if columns["business_id"] < len(line) else "missing"
                    reason = "blank ID" if not clean["business_id"] else f"invalid ID ({id_type})"
                    if re.fullmatch(r"[0-9]{1,12}", clean["business_id"]):
                        reason = "blank name"
                    raise ValueError(f"Missing or invalid business ID or name at worksheet row {i}: {reason}.")
                if any(value.startswith("=") for value in clean.values()):
                    raise ValueError(f"Formula in a projected field at worksheet row {i}.")
                clean["reported_formation_on"] = parse_report_date(clean["reported_formation_on"])
                if expected_day and not expected_day.isoformat() <= clean["reported_formation_on"] <= (end or expected_day).isoformat():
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

    def __init__(self, status, retry_after=None, *, now=None, stage="export"):
        self.status = status
        self.stage = stage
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
            "stage": self.stage,
            "retry_not_before_utc": self.not_before,
        }


def official(url):
    parsed = urlsplit(url)
    return parsed.scheme == "https" and parsed.hostname == HOST and not parsed.username and not parsed.password


def report_count(text):
    match = re.fullmatch(r"\s*[\d,]+\s*-\s*[\d,]+\s+of\s+([\d,]+)\s+items\s*", text, re.I)
    if match:
        return int(match[1].replace(",", ""))
    if re.fullmatch(r"\s*(no items(?: to display)?|0 items)\s*", text, re.I):
        return 0
    raise ValueError("The publisher did not expose a readable result count.")


def require_exportable(total):
    if type(total) is not int:
        raise ValueError("The report result count is not a verified integer.")
    if total == 0:
        raise ValueError("The report displayed zero matches; no workbook was requested.")
    if not 1 <= total <= PUBLIC_REPORT_LIMIT:
        raise ValueError(
            f"The report displayed {total:,} rows, above the {PUBLIC_REPORT_LIMIT:,}-row ceiling; "
            "no workbook was requested. Select one supported cohort."
        )


def publisher_stop(response, stage):
    return PublisherStop(response.status, response.headers.get("retry-after"), stage=stage)


def load_report(page, timeout_error, *, pause=sleep):
    """Retry only an ordinary GET, never the filter POST or workbook request."""
    for attempt in range(3):
        delay = 2 * (attempt + 1)
        try:
            response = page.goto(REPORT, wait_until="domcontentloaded", timeout=30_000)
        except timeout_error:
            if attempt == 2:
                raise
            pause(delay)
            continue
        if not response or not official(page.url):
            raise ValueError("The official public report did not load; no workbook was requested.")
        if response.ok:
            return
        stop = publisher_stop(response, "page")
        if response.status not in {500, 502, 503, 504} or response.headers.get("retry-after") or attempt == 2:
            raise stop
        pause(delay)


def verified_count(page):
    page.wait_for_function(
        r"""() => /of [\d,]+ items|no items|0 items/i.test(document.querySelector('#PublicSearch .k-pager-info')?.textContent ?? '')""",
        timeout=25_000,
    )
    page.locator(".k-loading-mask:visible").first.wait_for(state="hidden", timeout=15_000)
    return report_count(page.locator("#PublicSearch .k-pager-info").inner_text(timeout=8_000))


def choose_operator(page, control, text):
    # The list opens outside the filter form in an ARIA-associated Kendo popup.
    control.press("Alt+ArrowDown", timeout=8_000)
    page.get_by_role("option", name=text, exact=True).filter(visible=True).click(timeout=8_000)
    if control.locator(".k-input").inner_text(timeout=8_000).strip() != text:
        raise ValueError("The report did not accept the requested date operator.")


def apply_formation_date(page, day, end=None):
    """Apply one cohort using only the published grid's visible date controls."""
    prior = verified_count(page)
    header = page.get_by_role("columnheader").filter(has_text="Formation Date")
    header.locator("a.k-grid-filter").click(timeout=12_000)
    panel = page.locator(".k-filter-menu:visible")
    selectors = panel.get_by_role("listbox")
    dates = panel.get_by_role("combobox")
    if end and end != day:
        if selectors.count() != 3 or dates.count() != 2:
            raise ValueError("The report does not expose both date-range bounds; no filter submitted.")
        if selectors.nth(1).locator(".k-input").inner_text(timeout=8_000).strip().casefold() != "and":
            raise ValueError("The report did not expose intersecting date bounds; no filter submitted.")
        choose_operator(page, selectors.first, "Is after or equal to")
        choose_operator(page, selectors.last, "Is before or equal to")
        dates.nth(1).fill(end.strftime("%m/%d/%Y"))
    elif selectors.first.locator(".k-input").inner_text(timeout=8_000).strip() != "Is equal to":
        raise ValueError("The formation-date filter does not default to equality.")
    dates.first.fill(day.strftime("%m/%d/%Y"))
    with page.expect_response(
        lambda response: (
            official(response.url) and urlsplit(response.url).path.endswith("/Dataset/PublicSearch") and response.request.method == "POST"
        ),
        timeout=20_000,
    ) as pending:
        button = panel.get_by_role("button", name="Filter", exact=True)
        button.wait_for(state="visible", timeout=10_000)
        button.press("Enter", timeout=10_000)
    if not pending.value.ok:
        raise publisher_stop(pending.value, "filter")
    page.wait_for_function(
        r"""previous => {
            const text = document.querySelector('#PublicSearch .k-pager-info')?.textContent?.trim() ?? '';
            const matched = text.match(/of ([\d,]+) items/i);
            return /^(no items(?: to display)?|0 items)$/i.test(text)
                || (matched && Number(matched[1].replaceAll(',', '')) !== previous);
        }""",
        arg=prior,
        timeout=12_000,
    )
    return verified_count(page)


def download(workbook, timeout, executable, proxy, day=None, *, end=None, check_only=False, before_export=None):
    """Use the visible report form once and never retry the Excel submission."""
    from playwright.sync_api import Error, TimeoutError, sync_playwright

    statuses = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=executable, proxy={"server": proxy} if proxy else None)
        try:
            page = browser.new_page(accept_downloads=True, viewport={"width": 1920, "height": 1080})
            load_report(page, TimeoutError)
            page.get_by_role("heading", name="Mississippi Business Reports", exact=True).wait_for(timeout=12_000)
            count = apply_formation_date(page, day, end) if day else verified_count(page)
            if check_only:
                return statuses, count
            require_exportable(count)
            if before_export is not None:
                before_export()
            with page.expect_download(timeout=timeout * 1_000) as pending:
                with page.expect_response(
                    lambda response: official(response.url) and urlsplit(response.url).path.endswith("/ExportPublicSearch"),
                    timeout=timeout * 1_000,
                ) as generation:
                    page.get_by_role("link", name="Export To Excel", exact=True).click(timeout=12_000)
                generated = generation.value
                statuses.append(generated.status)
                if not generated.ok:
                    # Raising here cancels the waiter; an HTTP error cannot generate a workbook.
                    raise publisher_stop(generated, "export")
            result = pending.value
            target = urlsplit(result.url)
            if not official(result.url) and not (target.scheme == "blob" and official(target.path)):
                raise ValueError("The workbook download did not come from Mississippi Business Reports.")
            result.save_as(workbook)
        except Error as exc:
            detail = f" (export HTTP {statuses[-1]})" if statuses else ""
            raise ValueError(f"No completed official workbook{detail}: {str(exc).splitlines()[0]}") from exc
        finally:
            browser.close()
    return statuses, count


def cohort(day, end):
    """Describe the exact public form filter for checkpoint validation."""
    return [value.isoformat() if value else None for value in (day, end)]


def retain_download(root, workbook, statuses, publisher_total, day, end):
    """Save a completed official download before parsing, outside the site build."""
    require_exportable(publisher_total)
    if not 0 < workbook.stat().st_size <= MAX_BYTES:
        raise ValueError("Downloaded workbook is empty or exceeds the size limit.")
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    target = root / "source.xls"
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as copy, workbook.open("rb") as source:
        shutil.copyfileobj(source, copy, 1024 * 1024)
        copy.flush()
        os.fsync(copy.fileno())
    write_gate(
        root / "capture.json",
        {
            "source": REPORT,
            "formation_filter": cohort(day, end),
            "publisher_filtered_count": publisher_total,
            "export_http_statuses": statuses,
            "observed_at_utc": datetime.now(UTC).isoformat(),
            "bytes": target.stat().st_size,
            "workbook_sha256": file_sha256(target),
        },
    )


def retained_download(root, day, end):
    """Validate a retained workbook and its source receipt without network access."""
    if root.is_symlink() or not root.is_dir() or root.stat().st_mode & 0o077:
        raise ValueError("Use a private, non-symlink workbook checkpoint directory.")
    receipt, workbook = root / "capture.json", root / "source.xls"
    if not receipt.is_file() or not workbook.is_file() or receipt.is_symlink() or workbook.is_symlink():
        raise ValueError("Workbook checkpoint is incomplete; inspect it before requesting another export.")
    metadata = json.loads(receipt.read_text(encoding="utf-8"))
    if metadata.get("source") != REPORT or metadata.get("formation_filter") != cohort(day, end):
        raise ValueError("Workbook checkpoint source or formation filter differs from this run.")
    require_exportable(metadata.get("publisher_filtered_count"))
    statuses = metadata.get("export_http_statuses")
    if not isinstance(statuses, list) or len(statuses) != 1 or type(statuses[0]) is not int or not 200 <= statuses[0] < 300:
        raise ValueError("Workbook checkpoint has no successful export response.")
    if (
        not 0 < workbook.stat().st_size <= MAX_BYTES
        or workbook.stat().st_size != metadata.get("bytes")
        or file_sha256(workbook) != metadata.get("workbook_sha256")
    ):
        raise ValueError("Workbook checkpoint size or checksum does not match.")
    return workbook, metadata


def capture(
    output,
    *,
    existing=None,
    timeout=150,
    executable=None,
    proxy=None,
    day=None,
    end=None,
    before_export=None,
    checkpoint=None,
):
    """Write a sanitized SQLite ledger and receipt only after output reconciliation."""
    if output.exists():
        raise ValueError("Choose a new snapshot directory.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as temporary:
        tmp = Path(temporary)
        workbook = existing or tmp / "source.xls"
        observed = datetime.now(UTC).isoformat()
        options = {"day": day}
        if end is not None:
            options["end"] = end
        if before_export is not None:
            options["before_export"] = before_export
        if checkpoint is not None and checkpoint.exists():
            workbook, metadata = retained_download(checkpoint, day, end)
            statuses, publisher_total = metadata["export_http_statuses"], metadata["publisher_filtered_count"]
            observed = metadata["observed_at_utc"]
        elif existing is not None:
            statuses, publisher_total = [], None
        else:
            statuses, publisher_total = download(workbook, timeout, executable, proxy, **options)
            if checkpoint is not None:
                retain_download(checkpoint, workbook, statuses, publisher_total, day, end)
                workbook, metadata = retained_download(checkpoint, day, end)
                observed = metadata["observed_at_utc"]
        raw_sha = file_sha256(workbook)
        projected = tmp / "projected.csv"
        rows = project(workbook, projected, day, end)
        if publisher_total is not None and rows != publisher_total:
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
            "observed_at_utc": observed,
            "normalized_rows": count,
            "formation_date_filter": day.isoformat() if day and end is None else None,
            "formation_start_filter": day.isoformat() if day and end is not None else None,
            "formation_end_filter": end.isoformat() if end else None,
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


def write_gate(path, state):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        json.dump(state, tmp, indent=2)
        tmp.write("\n")
        tmp.flush()
        os.fsync(tmp.fileno())
        name = tmp.name
    Path(name).replace(path)


class GateActive(ValueError):
    def __init__(self, evidence):
        self.evidence = evidence
        super().__init__("The stored publisher stop or submission window is still active.")


def public_pass(output, gate, *, check_only=False, timeout=150, executable=None, proxy=None, day=None, end=None, checkpoint=None):
    """Share one private stop receipt across invocations and serialize UI access."""
    gate.parent.mkdir(parents=True, exist_ok=True)
    with gate.with_suffix(gate.suffix + ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not check_only and checkpoint is not None and checkpoint.exists():
            return capture(output, day=day, end=end, checkpoint=checkpoint)
        if state := pending_stop(gate):
            raise GateActive(state)

        def reserve_export():
            # The click may be sent before the browser sees any response. A
            # lost connection or process must not release this reservation.
            write_gate(
                gate,
                {
                    "source": REPORT,
                    "status": "retry",
                    "http_status": None,
                    "stage": "export",
                    "reason": "workbook submission reserved",
                    "retry_not_before_utc": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
                },
            )

        try:
            if check_only:
                _, count = download(None, timeout, executable, proxy, day, end=end, check_only=True)
                return {
                    "publisher": REPORT,
                    "publisher_filtered_count": count,
                    "maximum_public_rows": PUBLIC_REPORT_LIMIT,
                    "workbook_requested": False,
                    "eligible_count": 1 <= count <= PUBLIC_REPORT_LIMIT,
                }
            return capture(
                output,
                timeout=timeout,
                executable=executable,
                proxy=proxy,
                day=day,
                end=end,
                before_export=reserve_export,
                checkpoint=checkpoint,
            )
        except PublisherStop as exc:
            write_gate(gate, exc.evidence())
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workbook", type=Path, help="Validate a previously acquired official report without network access")
    parser.add_argument("--checkpoint-dir", type=Path, help="Private workbook receipt directory; defaults to OUTPUT.download")
    parser.add_argument("--formation-date", type=date.fromisoformat, help="One official date filter for a bounded diagnostic")
    parser.add_argument("--formation-start", type=date.fromisoformat, help="Inclusive start of one official date cohort")
    parser.add_argument("--formation-end", type=date.fromisoformat, help="Inclusive end of one official date cohort")
    parser.add_argument("--check-only", action="store_true", help="Read the displayed total without requesting a workbook")
    parser.add_argument("--timeout", type=int, default=150)
    parser.add_argument("--chromium", help="Optional installed Chromium executable")
    parser.add_argument("--failure-receipt", type=Path, help="Shared private stop/submission receipt (default: alongside output)")
    args = parser.parse_args()
    if not 30 <= args.timeout <= 300:
        parser.error("timeout must be between 30 and 300 seconds")
    if bool(args.formation_start) != bool(args.formation_end) or (
        args.formation_start and (args.formation_date or args.formation_end < args.formation_start)
    ):
        parser.error("Supply one formation date, or both ascending inclusive range bounds.")
    if args.workbook is not None and args.check_only:
        parser.error("Check-only is for the public report UI, not a workbook.")
    if args.checkpoint_dir is not None and (args.workbook is not None or args.check_only):
        parser.error("--checkpoint-dir applies only to the normal public collection command.")
    checkpoint = args.checkpoint_dir or args.output.with_name(args.output.name + ".download")
    if (
        not args.check_only
        and args.workbook is None
        and (
            checkpoint.is_symlink()
            or checkpoint.resolve().is_relative_to(args.output.resolve())
            or args.output.resolve().is_relative_to(checkpoint.resolve())
        )
    ):
        parser.error("Private checkpoint and normalized SQLite output must be separate directories.")
    day = args.formation_date or args.formation_start
    try:
        if args.workbook is not None:
            receipt = capture(args.output, existing=args.workbook, day=day, end=args.formation_end)
        else:
            gate = args.failure_receipt or args.output.parent / "ms-public-stop.json"
            receipt = public_pass(
                args.output,
                gate,
                check_only=args.check_only,
                timeout=args.timeout,
                executable=args.chromium,
                day=day,
                end=args.formation_end,
                proxy=os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy"),
                checkpoint=None if args.check_only else checkpoint,
            )
    except GateActive as exc:
        parser.exit(75 if exc.evidence["status"] == "retry" else 2, json.dumps(exc.evidence, indent=2) + "\n")
    except PublisherStop as exc:
        parser.exit(75 if exc.retryable else 2, json.dumps(exc.evidence(), indent=2) + "\n")
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Mississippi public export: {exc}\n")
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
