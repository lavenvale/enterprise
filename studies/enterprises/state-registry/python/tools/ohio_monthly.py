"""Project and ingest the Ohio Secretary of State's rotating monthly business reports."""

import argparse
import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from gvmt_registry import get_adapter
from gvmt_registry.ingest import ingest_csv
from gvmt_registry.store import Store

PAGE = "https://www.ohiosos.gov/business/business-reports"
ROOT = "https://publicfiles.ohiosos.gov/free/OnlineBusinessReports/"
SPECS = {
    "0010": "foreign-for-profit",
    "0030": "foreign-nonprofit",
    "0040": "foreign-professional",
    "0050": "domestic-for-profit",
    "0070": "domestic-nonprofit",
    "0080": "domestic-professional",
    "0090": "foreign-llc",
    "0100": "domestic-llc",
    "0110": "foreign-lp",
    "0120": "domestic-lp",
    "0210": "mergers-consolidations",
    "0220": "dissolutions-withdrawals",
    "0230": "cancellations",
    "0240": "reinstatements",
    "0250": "amendments-corrections",
}
FIELDS = ("registry_id", "document_id", "legal_name", "effective_date", "filing_type", "other_charter")


@dataclass(frozen=True)
class Projection:
    raw_rows: int
    comparable_other_charters: int


def project(path, clean):
    with path.open(encoding="cp1252", errors="replace", newline="") as source, clean.open("w", encoding="utf-8", newline="") as out:
        reader = csv.DictReader(source)
        aliases = (
            "TRANSACTION CODE DESCRIPTION",
            "TRANSACTION CODE DESCIPTION",
            "TRANACTION CODE DESCRIPTION",
            "TRANSASCTION CODE DESCRIPTION",
        )
        headers = set(reader.fieldnames or [])
        event = next((x for x in aliases if x in headers), None)
        required = {"CHARTER NUMBER", "DOCUMENT NUMBER", "EFFECTIVE DATE", "BUSINESS NAME"}
        if not event or not required <= headers:
            raise ValueError(f"Unexpected Ohio report schema: {path.name}")
        writer = csv.writer(out)
        writer.writerow(FIELDS)
        count = companions = 0
        for row in reader:
            if None in row or any(row[x] is None for x in required):
                raise ValueError(f"Malformed row at {path.name}:{reader.line_num}")
            other = (row.get("DEAD CHARTER NUMBER") or "").strip()
            writer.writerow([row["CHARTER NUMBER"], row["DOCUMENT NUMBER"], row["BUSINESS NAME"], row["EFFECTIVE DATE"], row[event], other])
            count += 1
            companions += bool(other)
        return Projection(count, companions)


def run(directory, db, output):
    adapter = get_adapter("OH")
    store = Store.sqlite(db)
    receipts = []
    output.mkdir(parents=True, exist_ok=True)
    try:
        for number, source in SPECS.items():
            filename = f"WI{number}R.TXT"
            raw = directory / filename
            clean = output / (source + ".csv")
            proof = project(raw, clean)
            with raw.open("rb") as stream:
                raw_digest = hashlib.file_digest(stream, "sha256").hexdigest()
            result = ingest_csv(store, adapter, adapter.source(source), clean)
            kept, low, high = store.execute(
                """SELECT COUNT(*),MIN(json_extract(payload,'$.effective_on')),MAX(json_extract(payload,'$.effective_on'))
                   FROM registry_record WHERE state='OH' AND source_key=?""",
                (source,),
            ).fetchone()
            receipts.append(
                dict(
                    source=source,
                    official_file=ROOT + filename,
                    raw_sha256=raw_digest,
                    raw_rows=proof.raw_rows,
                    normalized_rows=kept,
                    reported_effective_first=low,
                    reported_effective_last=high,
                    reports_other_charter=proof.comparable_other_charters,
                    import_result=result,
                )
            )
        if store.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Ohio SQLite integrity check failed.")
        return {
            "state": "OH",
            "official_directory": PAGE,
            "coverage": "Rotating monthly reports, not statewide registry history.",
            "reports": receipts,
            "counts": store.counts(),
        }
    finally:
        store.connection.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("downloaded_reports", type=Path)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = run(args.downloaded_reports, args.database, args.output)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
