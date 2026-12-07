"""Reduce an official Alaska registry export to its six public business fields."""
import argparse
import csv
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import os

from gvmt_registry import get_adapter
from gvmt_registry.ingest import ingest_csv
from gvmt_registry.store import Store

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("publisher_csv", type=Path)
parser.add_argument("private_workspace", type=Path)
args = parser.parse_args()
os.umask(0o077)
adapter = get_adapter("AK")
source = adapter.source("corporations-download")
url, coverage, fields = source.url, source.coverage, source.fields
raw = args.publisher_csv
with raw.open("rb") as stream:
    raw_sha = hashlib.file_digest(stream, "sha256").hexdigest()
work = args.private_workspace / "AK" / raw_sha[:16]
work.mkdir(parents=True, exist_ok=True)
path = work / "projection.csv"
ids = set()
status = {}
n = 0
with raw.open(encoding="utf-8-sig", newline="") as stream, path.open("w", encoding="utf-8", newline="") as out:
    reader = csv.DictReader(stream)
    if not set(fields.values()) <= set(reader.fieldnames or []):
        raise ValueError("Alaska schema did not match.")
    writer = csv.DictWriter(out, fieldnames=list(fields.values()))
    writer.writeheader()
    for row in reader:
        n += 1
        identity = (row["ENTITYNUMBER"] or "").strip()
        if None in row or not identity or not (row["LEGALNAME"] or "").strip() or identity in ids:
            raise ValueError(f"Malformed or duplicate source row at row {n}.")
        ids.add(identity)
        status[row["STATUS"]] = status.get(row["STATUS"], 0) + 1
        writer.writerow({key: row[key] for key in fields.values()})

db = Store.sqlite(work / "registry.sqlite")
try:
    checkpoint = ingest_csv(db, adapter, source, path)
    rows = db.counts()["registry_record"]
    assert n == len(ids) == checkpoint["source_rows"] == checkpoint["accepted"] == rows
    assert checkpoint["rejected"] == 0 and checkpoint["done"]
    assert db.execute("PRAGMA quick_check").fetchone()[0] == "ok"
finally:
    db.connection.close()
receipt = dict(state="AK", source=source.key, citation=url, coverage=coverage, captured_at=datetime.now(UTC).isoformat(),
               source_rows=n, normalized_rows=rows, distinct_ids=len(ids), rejected=0, status_counts=status,
               source_sha256=raw_sha, source_bytes=raw.stat().st_size, projection_sha256=checkpoint["revision"],
               retained_fields=list(fields.values()), integrity="ok", historical_registry_complete=False)
payload = json.dumps(receipt, indent=2) + "\n"
(work / "receipt.json").write_text(payload)
print(payload)
