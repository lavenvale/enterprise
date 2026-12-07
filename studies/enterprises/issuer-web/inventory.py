"""Build a source-backed review queue, not a claim of nationwide coverage."""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import sqlite3
from collections import defaultdict
from datetime import date
from pathlib import Path

FORMATION = {
    "formation": "day",
    "charter": "day",
    "issuer-formation": "day",
    "issuer-formation-month-anchor": "month",
    "issuer-formation-year-anchor": "year",
    "company-establishment": "day",
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS issuer (
  issuer_id TEXT PRIMARY KEY, name TEXT NOT NULL, formation_day TEXT,
  formation_precision TEXT, formation_evidence TEXT NOT NULL, formation_status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS review (
  issuer_id TEXT PRIMARY KEY REFERENCES issuer(issuer_id), official_url TEXT NOT NULL,
  identity_evidence TEXT NOT NULL, reviewed_endpoints TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS capture (
  issuer_id TEXT REFERENCES issuer(issuer_id), url TEXT, kind TEXT, attempted_at TEXT,
  status TEXT NOT NULL, details TEXT NOT NULL, PRIMARY KEY(issuer_id,url,kind,attempted_at)
);
"""


def connect(path: Path) -> sqlite3.Connection:
    """Open the durable queue using foreign-key checks."""
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript(SCHEMA)
    return db


def source_rows(root: Path):
    """Read narrative records plus the distinct SEC CIK source population."""
    directory = root / "transactions"
    files = [directory / "entities.csv", directory / "historical-entities.csv", directory / "formation-and-breakups.csv"]
    files.extend(sorted((directory / "sector").glob("*-entities.csv")))
    names, formations = {}, defaultdict(set)
    for path in files:
        if not path.is_file():
            continue
        with path.open(encoding="utf-8-sig", newline="") as data:
            for row in csv.DictReader(data):
                key = "entity:" + row["company_id"]
                names.setdefault(key, row["name"])
                precision = FORMATION.get(row.get("event", ""))
                evidence = row.get("source_url", "")
                if precision and evidence.startswith("https://"):
                    stamp = date.fromisoformat(row["date"])
                    normalized = stamp.isoformat()[: {"day": 10, "month": 7, "year": 4}[precision]]
                    formations[key].add((normalized, precision, evidence))
    registry = root / "seed/cik-roster.csv.gz"
    if registry.is_file():
        with gzip.open(registry, "rt", encoding="utf-8-sig", newline="") as data:
            for row in csv.DictReader(data):
                cik = row["cik"]
                if len(cik) != 10 or not cik.isascii() or not cik.isdigit():
                    raise ValueError(f"Invalid CIK: {cik}")
                names["cik:" + cik] = row["sec_name"]
    for key, name in sorted(names.items()):
        evidence = sorted(formations[key])
        best = max((x[0] for x in evidence), key=len, default=None)
        if best and all(best.startswith(x[0]) for x in evidence):
            precision = {4: "year", 7: "month", 10: "day"}[len(best)]
            status = "documented"
        else:
            best, precision, status = None, None, "conflicting" if evidence else "unknown"
        yield key, name, best, precision, json.dumps(evidence), status


def prepare(db: sqlite3.Connection, root: Path) -> None:
    """Rebuild roster facts without replacing existing review and capture history."""
    rows = list(source_rows(root))
    if not rows:
        raise ValueError("No existing entity or issuer records found")
    with db:
        db.executemany(
            "INSERT INTO issuer VALUES (?,?,?,?,?,?) ON CONFLICT(issuer_id) DO UPDATE SET "
            "name=excluded.name,formation_day=excluded.formation_day,formation_precision=excluded.formation_precision,"
            "formation_evidence=excluded.formation_evidence,formation_status=excluded.formation_status",
            rows,
        )


def queue(db: sqlite3.Connection, limit: int, reviewed_only: bool = False, offset: int = 0):
    """Yield comparable year/month/day keys newest first, then unknown dates."""
    return db.execute(
        "SELECT issuer.*,review.official_url,review.identity_evidence,review.reviewed_endpoints FROM issuer "
        "LEFT JOIN review USING (issuer_id) WHERE (?=0 OR review.issuer_id IS NOT NULL) "
        "ORDER BY formation_day IS NULL, formation_day DESC, issuer_id LIMIT ? OFFSET ?",
        (int(reviewed_only), limit, offset),
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--study", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--print", type=int, default=0, dest="show")
    parser.add_argument("--offset", type=int, default=0)
    args = parser.parse_args()
    if args.show < 0 or args.offset < 0:
        parser.error("Counts cannot be negative")
    with connect(args.database) as db:
        prepare(db, args.study)
        if args.show:
            for row in queue(db, args.show, offset=args.offset):
                item = dict(row)
                item["formation_evidence"] = json.loads(item["formation_evidence"])
                print(json.dumps(item, ensure_ascii=False))
        else:
            for row in db.execute(
                "SELECT formation_status,count(*) AS rows FROM issuer GROUP BY formation_status ORDER BY formation_status"
            ):
                print(f"{row['formation_status']}: {row['rows']}")


if __name__ == "__main__":
    main()
