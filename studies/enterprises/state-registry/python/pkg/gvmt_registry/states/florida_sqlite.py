"""Load pinned Florida Sunbiz corporate projections into compact private SQLite shards."""

import argparse
from concurrent.futures import ProcessPoolExecutor
from contextlib import closing
import csv
from datetime import date
import gzip
from hashlib import file_digest
import json
from pathlib import Path
import re
import shutil
import sqlite3


URL = "https://dos.fl.gov/sunbiz/other-services/data-downloads/quarterly-data/"
FLOOR = 4 * 1024**3
BATCH = 20_000
DATE_BASIS = "Florida date filed only; not necessarily original formation"
MEMBERS = tuple(f"cordata{i}.txt" for i in range(10))
FIELDS = ("document_number", "legal_name", "status", "filing_type", "formation_filing_date", "source_line")
SHA256 = re.compile(r"[a-f0-9]{64}\Z")
ID = re.compile(r"[A-Z0-9]{6,12}\Z")
SCHEMA = """
CREATE TABLE entity(
    document_number TEXT PRIMARY KEY, legal_name TEXT NOT NULL, status TEXT NOT NULL,
    filing_type TEXT NOT NULL, filing_on TEXT, source_line INTEGER NOT NULL
) WITHOUT ROWID;
CREATE TABLE source_receipt(key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID;
CREATE VIEW registry_record AS
    SELECT 'FL' AS state, 'quarterly-master' AS source_key, document_number AS record_key,
           'US-FL:registry:'||document_number AS entity_key,
           json_object('state','FL','source_key','quarterly-master','record_key',document_number,
               'registry_identifier',document_number,'legal_name',legal_name,'status',status,
               'entity_type',filing_type,'registry_reported_filing_on',filing_on,
               'kind','registration','namespace','registry','source_line',source_line) AS payload
    FROM entity;
"""


def manifest(path):
    with path.open(encoding="utf-8") as stream:
        pin = json.load(stream)
    if not SHA256.fullmatch(pin["archive_sha256"]):
        raise ValueError("invalid pinned source hash")
    parts = pin["parts"]
    if tuple(p["member"] for p in parts) != MEMBERS:
        raise ValueError("manifest must pin all ten distinct quarterly members in order")
    if any(type(p["rows"]) is not int or p["rows"] <= 0 or not SHA256.fullmatch(p["csv_sha256"]) for p in parts):
        raise ValueError("manifest has an invalid part length or hash")
    if sum(p["rows"] for p in parts) != pin["rows"]:
        raise ValueError("pin aggregate differs from its parts")
    return pin


def reserve(directory):
    if shutil.disk_usage(directory).free < FLOOR:
        raise OSError("SQLite import paused at the 4 GiB disk reserve")


def local_input(directory, filename):
    path = (directory / filename).resolve()
    if not path.is_relative_to(directory.resolve()):
        raise ValueError("member paths must remain within the projection directory")
    return path


def verify_input(source, member, pin, expected):
    path = local_input(source, member + ".csv.gz")
    with local_input(source, member + ".receipt.json").open(encoding="utf-8") as stream:
        receipt = json.load(stream)
    if (receipt["member"] != member or receipt["source_family"] != "quarterly-master"
            or receipt["source_sha256"] != pin or receipt["projected"] != expected["rows"]):
        raise ValueError("normalized receipt does not reconcile with the trusted manifest")
    with path.open("rb") as stream:
        compressed = file_digest(stream, "sha256").hexdigest()
    with gzip.open(path, "rb") as stream:
        logical = file_digest(stream, "sha256").hexdigest()
    if compressed != receipt["output_sha256"] or logical != expected["csv_sha256"]:
        raise ValueError("normalized file failed compressed or logical checksum")
    return path, compressed


def convert(row, number, prior_line):
    doc, name, status, filing_type, filed, line = row
    position = int(line)
    if not ID.fullmatch(doc) or int(doc[-1]) != number or not name.strip() or position <= prior_line:
        raise ValueError("invalid entity ID, shard suffix, name or source-line ordering")
    if status not in {"A", "I", ""}:
        raise ValueError("unexpected source status")
    if filed and date.fromisoformat(filed).isoformat() != filed:
        raise ValueError("unexpected Florida filing date syntax")
    return doc, name, status, filing_type, filed or None, position


def verify_db(db, part, expected):
    count, outside = db.execute("""
        SELECT COUNT(*), COALESCE(SUM(substr(document_number,-1) != ?),0) FROM entity
    """, (str(part),)).fetchone()
    if count != expected or outside or db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("SQLite integrity, count or partition failed")
    return {"part": part, "rows": count, "off_partition_ids": outside, "sqlite_integrity": "ok"}


def load(args):
    source, output, pin, expected = args
    member = expected["member"]
    part = MEMBERS.index(member)
    path, compressed = verify_input(source, member, pin, expected)
    target = output / f"quarterly-part-{part}.sqlite"
    if target.exists():
        with closing(sqlite3.connect(target.as_uri() + "?mode=ro", uri=True)) as db:
            receipt = dict(db.execute("SELECT key,value FROM source_receipt"))
            if (receipt["source_sha256"], receipt["output_sha256"], receipt["member"], int(receipt["count"])) != (
                pin, compressed, member, expected["rows"],
            ):
                raise ValueError("existing SQLite shard differs; use a new directory")
            return verify_db(db, part, expected["rows"])
    reserve(output)
    scratch = target.with_suffix(".sqlite.part")
    scratch.touch(mode=0o600, exist_ok=False)
    with closing(sqlite3.connect(scratch)) as db, gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
        db.executescript(SCHEMA)
        reader = csv.reader(stream)
        if tuple(next(reader, ())) != FIELDS:
            raise ValueError("unexpected normalized header")
        batch = []
        position = 0
        for row in reader:
            record = convert(row, part, position)
            position = record[-1]
            batch.append(record)
            if len(batch) == BATCH:
                with db:
                    db.executemany("INSERT INTO entity VALUES (?,?,?,?,?,?)", batch)
                batch.clear()
                reserve(output)
        with db:
            db.executemany("INSERT INTO entity VALUES (?,?,?,?,?,?)", batch)
            db.executemany("INSERT INTO source_receipt VALUES (?,?)", {
                "url": URL, "member": member, "source_sha256": pin, "output_sha256": compressed,
                "count": str(expected["rows"]), "csv_sha256": expected["csv_sha256"], "date_basis": DATE_BASIS,
            }.items())
        result = verify_db(db, part, expected["rows"])
    scratch.rename(target)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projections", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=3, choices=(1, 2, 3, 4))
    parser.add_argument("--part", type=int, action="append", choices=range(10), help="optional explicit subset")
    args = parser.parse_args()
    pin = manifest(args.manifest)
    output = args.work.resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=True)
    if output.stat().st_mode & 0o077:
        raise ValueError("SQLite output directory must be private")
    selected = sorted(set(args.part)) if args.part is not None else range(10)
    tasks = [(args.projections.resolve(), output, pin["archive_sha256"], pin["parts"][i]) for i in selected]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        parts = list(pool.map(load, tasks))
    print(json.dumps({
        "archive_sha256": pin["archive_sha256"], "parts": parts, "rows": sum(p["rows"] for p in parts),
        "off_partition_ids": sum(p["off_partition_ids"] for p in parts), "date_basis": DATE_BASIS,
        "scope": "quarterly corporate master only",
    }, indent=2))


if __name__ == "__main__":
    main()
