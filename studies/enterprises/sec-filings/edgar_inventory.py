"""Cache, audit, and search the SEC public EDGAR master-index archive."""

import argparse
import csv
import gzip
import hashlib
import json
import os
import re
import threading
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ARCHIVES = "https://www.sec.gov/Archives/"
START_YEAR = 1993
AS_OF = date(2026, 12, 7)
QUARTERS = tuple(f"{year}-Q{q}" for year in range(START_YEAR, AS_OF.year + 1) for q in range(1, 5))
LATEST = QUARTERS[-1]
ROOT = Path(__file__).resolve().parent
PROJECT = "gvmt public archival research (public project https://github.com/emmeowzing/gvmt)"
HEADER = "CIK|Company Name|Form Type|Date Filed|Filename"
PUBLIC_PATH = re.compile(r"edgar/data/\d+/(?:\d+/)?([0-9]{10}-[0-9]{2}-[0-9]{6})\.txt\Z")
ACCESSION = re.compile(r"[0-9]{10}-[0-9]{2}-[0-9]{6}\Z")
QUARTER_FIELDS = (
    "source_quarter",
    "archive_url",
    "coverage_status",
    "archive_data_received",
    "first_filing_date",
    "last_filing_date",
    "index_rows",
    "distinct_ciks",
    "distinct_accessions",
    "scope_spill_rows",
    "repeated_index_rows",
    "malformed_rows",
    "gzip_bytes",
    "sha256",
    "http_last_modified",
    "retrieved_utc",
)
GATE = threading.Lock()
LAST_START = 0.0


def permitted_start():
    global LAST_START
    with GATE:
        remaining = LAST_START + 0.42 - time.monotonic()
        if remaining > 0:
            time.sleep(remaining)
        LAST_START = time.monotonic()


def request(url, user_agent, target, gzip_payload=False, max_bytes=None):
    target.parent.mkdir(parents=True, exist_ok=True)
    intermediate = target.with_suffix(target.suffix + ".partial")
    for attempt in range(3):
        try:
            permitted_start()
            with urlopen(Request(url, headers={"User-Agent": user_agent, "Accept-Encoding": "identity"}), timeout=45) as response:
                if max_bytes is not None and int(response.headers.get("Content-Length") or 0) > max_bytes:
                    raise ValueError(f"response exceeds {max_bytes} bytes")
                with intermediate.open("wb") as dst:
                    length = 0
                    while data := response.read(256 * 1024):
                        length += len(data)
                        if max_bytes is not None and length > max_bytes:
                            raise ValueError(f"response exceeds {max_bytes} bytes")
                        dst.write(data)
                headers = {
                    "http_last_modified": response.headers.get("Last-Modified") or "",
                    "retrieved_utc": datetime.now(UTC).isoformat(timespec="seconds"),
                }
            if gzip_payload:
                with gzip.open(intermediate, "rb") as h:
                    if HEADER.encode() not in h.read(4096):
                        raise ValueError("SEC archive missing master-index header")
            elif not intermediate.stat().st_size:
                raise ValueError("empty document")
            intermediate.replace(target)
            return headers
        except HTTPError as error:
            if error.code in {401, 403, 404}:
                raise
            if attempt == 2:
                raise
            retry = error.headers.get("Retry-After", "")
            time.sleep(max(2**attempt, float(retry) if retry.isdigit() else 0))
        except (URLError, TimeoutError, OSError):
            if attempt == 2:
                raise
            time.sleep(2**attempt)
        finally:
            intermediate.unlink(missing_ok=True)


def archive_url(quarter):
    return f"{ARCHIVES}edgar/full-index/{quarter[:4]}/QTR{quarter[-1]}/master.gz"


def fetch_one(quarter, cache, agent, refresh_latest):
    target = cache / f"{quarter}.gz"
    receipt = cache / f"{quarter}.json"
    if target.exists() and receipt.exists() and not (refresh_latest and quarter == LATEST):
        return quarter, "cached"
    try:
        headers = request(archive_url(quarter), agent, target, gzip_payload=True, max_bytes=32 * 1024**2)
        receipt.write_text(json.dumps(headers) + "\n")
        return quarter, "fetched"
    except Exception as e:
        return quarter, f"ERROR {type(e).__name__}: {e}"


def describe(line):
    if not line.startswith("Last Data Received:"):
        return ""
    return line.split(":", 1)[1].strip()


def index_lines(path):
    with gzip.open(path, "rt", encoding="latin-1") as f:
        found_header = False
        for raw in f:
            row = raw.rstrip("\r\n")
            if not found_header:
                if row == HEADER:
                    found_header = True
                elif observed := describe(row):
                    yield "archive_data_received", observed
                continue
            if not row or all(c == "-" for c in row):
                continue
            data = row.split("|")
            if len(data) != 5:
                yield "malformed", None
                continue
            cik, name, form, filed, file = data
            match = PUBLIC_PATH.fullmatch(file)
            if not cik.isdecimal() or not form or not match:
                yield "malformed", None
                continue
            try:
                day = date.fromisoformat(filed)
            except ValueError:
                yield "malformed", None
                continue
            yield "filing", (cik, name, form, day, file, match[1])
        if not found_header:
            raise ValueError(f"No SEC master header in {path.name}")


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def analyze(cache, out):
    def annual_rec():
        return dict(index_rows=0, forms=Counter(), ciks=set(), first="", last="", source_quarters=set())

    annual = defaultdict(annual_rec)
    quarters = []
    blank_names = 0
    for quarter in QUARTERS:
        path = cache / (quarter + ".gz")
        receipt = cache / (quarter + ".json")
        stat = dict(source_quarter=quarter, archive_url=archive_url(quarter), coverage_status="missing")
        if not path.exists():
            quarters.append(stat)
            continue
        stat["coverage_status"] = (
            "partial_in_progress" if quarter == LATEST else "legacy_sparse_archive" if quarter < "1994-Q3" else "closed_index"
        )
        stat.update(gzip_bytes=path.stat().st_size, sha256=sha(path))
        if receipt.exists():
            stat.update(json.loads(receipt.read_text()))
        ciks, accession, keys = set(), set(), set()
        minimum, maximum, repeated, malformed, spilled = "", "", 0, 0, 0
        for kind, item in index_lines(path):
            if kind == "archive_data_received":
                stat[kind] = item
                continue
            if kind == "malformed":
                malformed += 1
                continue
            cik, name, form, day, file, acc = item
            filed = str(day)
            filed_quarter = f"{day.year}-Q{(day.month - 1) // 3 + 1}"
            spilled += filed_quarter != quarter
            key = cik, form, filed, file
            if key in keys:
                repeated += 1
                continue
            keys.add(key)
            blank_names += not name
            ciks.add(cik)
            accession.add(acc)
            minimum = min(minimum, filed) if minimum else filed
            maximum = max(maximum, filed)
            if day <= AS_OF:
                y = annual[day.year]
                y["index_rows"] += 1
                y["forms"][form] += 1
                y["ciks"].add(cik)
                y["source_quarters"].add(quarter)
                y["first"] = min(y["first"], filed) if y["first"] else filed
                y["last"] = max(y["last"], filed)
        stat.update(
            index_rows=len(keys),
            distinct_ciks=len(ciks),
            distinct_accessions=len(accession),
            scope_spill_rows=spilled,
            repeated_index_rows=repeated,
            malformed_rows=malformed,
            first_filing_date=minimum,
            last_filing_date=maximum,
        )
        quarters.append(stat)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "quarters.csv", quarters, QUARTER_FIELDS)
    year_rows, form_rows = [], []
    for year, y in sorted(annual.items()):
        year_rows.append(
            dict(
                filed_year=year,
                index_rows=y["index_rows"],
                distinct_ciks=len(y["ciks"]),
                first_filing_date=y["first"],
                last_filing_date=y["last"],
                source_quarters="|".join(sorted(y["source_quarters"])),
            )
        )
        form_rows.extend(dict(filed_year=year, form=form, index_rows=n) for form, n in sorted(y["forms"].items()))
    if year_rows:
        write_csv(out / "annual.csv", year_rows, tuple(year_rows[0]))
        write_csv(out / "annual-by-form.csv", form_rows, tuple(form_rows[0]))
    census = dict(
        study_cutoff=str(AS_OF),
        requested_quarters=len(QUARTERS),
        archived_quarters=sum(r["coverage_status"] != "missing" for r in quarters),
        missing_quarters=[r["source_quarter"] for r in quarters if r["coverage_status"] == "missing"],
        valid_quarter_rows=sum(r.get("index_rows", 0) for r in quarters),
        study_cutoff_annual_rows=sum(r["index_rows"] for r in year_rows),
        first_indexed_filing=min((r["first_filing_date"] for r in quarters if r.get("first_filing_date")), default=""),
        latest_indexed_filing=max((r["last_filing_date"] for r in quarters if r.get("last_filing_date")), default=""),
        malformed_rows=sum(r.get("malformed_rows", 0) for r in quarters),
        scope_spill_rows=sum(r.get("scope_spill_rows", 0) for r in quarters),
        repeated_quarter_rows=sum(r.get("repeated_index_rows", 0) for r in quarters),
        archive_gzip_bytes=sum(r.get("gzip_bytes", 0) for r in quarters),
        filing_documents_downloaded_by_inventory=0,
        source_rows_without_company_name=blank_names,
    )
    (out / "inventory.json").write_text(json.dumps(census, indent=2) + "\n")
    print(json.dumps(census, indent=2))


def write_csv(path, rows, fields):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def rows_for(cache, accession=None, cik=None, quarter=None):
    for q in (quarter,) if quarter else QUARTERS:
        path = cache / (q + ".gz")
        if not path.exists():
            continue
        for kind, v in index_lines(path):
            if kind == "filing" and (not accession or v[5] == accession) and (not cik or int(v[0]) == int(cik)):
                yield dict(
                    quarter=q,
                    cik=v[0],
                    company_name=v[1],
                    form=v[2],
                    filing_date=str(v[3]),
                    accession=v[5],
                    archive_path=v[4],
                    public_submission_url=ARCHIVES + v[4],
                )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, required=True)
    sub = p.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("fetch-indexes")
    fetch.add_argument("--refresh-latest", action="store_true")
    audit = sub.add_parser("audit")
    audit.add_argument("--output", type=Path, default=ROOT)
    find = sub.add_parser("find")
    find.add_argument("--accession")
    find.add_argument("--cik")
    find.add_argument("--quarter", choices=QUARTERS)
    one = sub.add_parser("fetch-one-submission")
    one.add_argument("--accession", required=True)
    one.add_argument("--cik")
    one.add_argument("--quarter", choices=QUARTERS)
    one.add_argument("--output", type=Path, required=True)
    one.add_argument("--max-bytes", type=int, default=64 * 1024**2)
    a = p.parse_args()
    if getattr(a, "accession", None) and not ACCESSION.fullmatch(a.accession):
        p.error("unexpected accession format")
    if getattr(a, "cik", None) and not a.cik.isdecimal():
        p.error("CIK must be digits")
    if a.command == "fetch-indexes":
        agent = os.environ.get("SEC_USER_AGENT") or PROJECT
        with ThreadPoolExecutor(max_workers=4) as workers:
            future = [workers.submit(fetch_one, q, a.cache, agent, a.refresh_latest) for q in QUARTERS]
            failures = 0
            for f in as_completed(future):
                q, msg = f.result()
                print(q, msg, flush=True)
                failures += msg.startswith("ERROR")
        if failures:
            raise SystemExit(f"{failures} archive requests failed; rerun to resume missing quarters")
    elif a.command == "audit":
        analyze(a.cache, a.output)
    elif a.command == "find":
        if not (a.accession or a.cik):
            p.error("provide --accession or --cik")
        for row in rows_for(a.cache, a.accession, a.cik, a.quarter):
            print(json.dumps(row, ensure_ascii=False))
    else:
        agent = os.environ.get("SEC_USER_AGENT")
        if not agent:
            p.error("Use a descriptive SEC_USER_AGENT containing your own project contact for document requests")
        hits = list(rows_for(a.cache, a.accession, a.cik, a.quarter))
        paths = {row["archive_path"] for row in hits}
        if not paths or len(paths) != 1:
            p.error(f"expected one known archive path, found {len(paths)}; specify --cik or --quarter")
        url = ARCHIVES + paths.pop()
        if a.output.exists():
            p.error("refusing to overwrite existing output file")
        meta = request(url, agent, a.output, max_bytes=a.max_bytes)
        print(json.dumps(dict(url=url, sha256=sha(a.output), bytes=a.output.stat().st_size, **meta)))


if __name__ == "__main__":
    main()
