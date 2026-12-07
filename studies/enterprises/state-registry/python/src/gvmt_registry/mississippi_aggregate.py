"""Resume verified Mississippi snapshots and reconcile them by registry ID."""

import csv
import hashlib
import json
import re
import sqlite3
from collections import Counter
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime
from itertools import islice
from pathlib import Path
from urllib.parse import urlsplit

from .api import get_adapter
from .models import Record, codec

PUBLIC_CAP = 300_000
SOURCES = {"reviewed-day": 1, "public-capped": 2, "official-full": 3}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def receipt(path):
    return json.loads(path.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Capture:
    path: Path
    kind: str
    observation: str
    count: int
    sha256: str
    day: str | None = None

    @property
    def key(self):
        identity = (self.kind, self.observation, self.count, self.sha256, self.day)
        return "ms-v1:" + hashlib.sha256(json.dumps(identity).encode()).hexdigest()


def staged_inputs(folder):
    for path in sorted(folder.glob("MS-*.csv")):
        info = receipt(path.with_suffix(".json"))
        if path.stem.startswith("MS-public-"):
            day = info["formation_date_filter"]
            count = info["normalized_rows"]
            if (
                path.stem != f"MS-public-{day}"
                or date.fromisoformat(day).isoformat() != day
                or info["acquisition"] != "official-public-export"
                or info["source"] != "public-capped"
                or info["full_registry"]
                or count != info["publisher_filtered_count"]
                or not 0 < count <= PUBLIC_CAP
            ):
                raise ValueError("Invalid Mississippi filtered-public receipt.")
            yield Capture(path, "public-capped", info["observed_at_utc"], count, info["site_projection_sha256"], day)
        elif re.fullmatch(r"MS-\d{4}-\d{2}-\d{2}", path.stem):
            day = path.stem.removeprefix("MS-")
            count = info["official_report_match_count"]
            if date.fromisoformat(day).isoformat() != day or not 0 < count <= PUBLIC_CAP:
                raise ValueError("Invalid Mississippi reviewed-day receipt.")
            yield Capture(path, "reviewed-day", info["reviewed_on_utc"], count, info["projected_csv_sha256"], day)


def verified_database(folder, kind):
    if kind not in {"official-full", "public-capped"}:
        raise ValueError("SQLite input must be a verified public or full capture.")
    info = receipt(folder / "evidence.json")
    path = folder / "registry.sqlite"
    count = info["normalized_rows"]
    if info["state"] != "MS" or info["source"] != kind or type(count) is not int or count <= 0:
        raise ValueError("The receipt does not identify this Mississippi source.")
    if kind == "official-full":
        reference = urlsplit(info["agency_reference"])
        host = reference.hostname or ""
        imported = info["import_receipt"]
        if (
            reference.scheme != "https"
            or not (host == "sos.ms.gov" or host.endswith(".sos.ms.gov"))
            or reference.username is not None
            or reference.password is not None
            or reference.query
            or reference.fragment
            or count <= PUBLIC_CAP
            or count != info["agency_expected_rows"]
            or not info["agency_scope"].strip()
            or not imported["done"]
            or imported["accepted"] != count
            or imported["rejected"] != 0
        ):
            raise ValueError("The full Mississippi capture lacks matching official scope or count.")
        observation = date.fromisoformat(info["snapshot_date"]).isoformat()
        day = None
    else:
        day = info.get("formation_date_filter")
        datetime.fromisoformat(info["observed_at_utc"])
        if (
            info.get("acquisition") != "official-public-export"
            or info.get("full_registry") is not False
            or info.get("publisher") != "https://corp.sos.ms.gov/corpreporting/Corp/BusinessSearch3"
            or count > PUBLIC_CAP
            or (day is not None and (date.fromisoformat(day).isoformat() != day or info["publisher_filtered_count"] != count))
        ):
            raise ValueError("The bounded capture lacks verified Mississippi public-report evidence.")
        observation = info["observed_at_utc"]
    return Capture(path, kind, observation, count, info["sqlite_sha256"], day)


def project(capture):
    """Read only the approved, normalized business projection."""
    if capture.path.suffix == ".csv":
        adapter = get_adapter("MS")
        with capture.path.open(newline="", encoding="utf-8") as stream:
            for raw in csv.DictReader(stream):
                row = adapter.project(adapter.source(capture.kind), raw)
                if row is None:
                    raise ValueError("Invalid Mississippi projected record.")
                yield row, raw.get("reported_formation_on") or raw.get("source_formation_date"), raw.get("domicile")
        return
    with closing(sqlite3.connect(capture.path.resolve().as_uri() + "?mode=ro", uri=True)) as source:
        if source.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Mississippi SQLite integrity check failed.")
        for (payload,) in source.execute("SELECT payload FROM registry_record ORDER BY record_key"):
            row = codec.structure(json.loads(payload), Record)
            yield row, codec.unstructure(row.registry_reported_formation_on), row.domicile


class Aggregator:
    """Persist receipt-bound input offsets; only complete inputs are selectable."""

    def __init__(self, connection):
        self.db = connection
        self.db.executescript("""
            PRAGMA foreign_keys=ON;
            CREATE TABLE IF NOT EXISTS ms_capture(
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, observed TEXT NOT NULL,
                priority INTEGER NOT NULL, next_row INTEGER NOT NULL, complete INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS ms_observation(
                capture TEXT NOT NULL REFERENCES ms_capture(id), business_id TEXT NOT NULL, payload TEXT NOT NULL,
                PRIMARY KEY(capture,business_id));
            CREATE INDEX IF NOT EXISTS ms_observation_business ON ms_observation(business_id);
        """)

    def add(self, capture, batch=5_000):
        if capture.kind not in SOURCES or type(capture.count) is not int or capture.count < 1 or batch < 1:
            raise ValueError("Invalid Mississippi capture parameters.")
        if digest(capture.path) != capture.sha256:
            raise ValueError("Mississippi capture checksum mismatch.")
        with self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO ms_capture VALUES(?,?,?,?,0,0)",
                (capture.key, capture.kind, capture.observation, SOURCES[capture.kind]),
            )
        offset, complete = self.db.execute("SELECT next_row,complete FROM ms_capture WHERE id=?", (capture.key,)).fetchone()
        if complete:
            return
        entries = project(capture)
        try:
            for _ in range(offset):
                if next(entries, None) is None:
                    raise ValueError("Capture is shorter than its checkpoint.")
            while chunk := list(islice(entries, batch)):
                payloads = []
                for row, day, domicile in chunk:
                    if (
                        row.state != "MS"
                        or row.source_key != capture.kind
                        or row.namespace != "registry"
                        or re.fullmatch(r"[0-9]{1,12}", row.registry_identifier) is None
                        or not row.legal_name
                        or (capture.day is not None and day != capture.day)
                    ):
                        raise ValueError("Mississippi capture contains a row outside its verified source or date.")
                    payload = {
                        "state": "MS",
                        "source": capture.kind,
                        "record": row.record_key,
                        "charter": row.registry_identifier,
                        "name": row.legal_name,
                        "type": row.entity_type,
                        "date": day,
                        "date_basis": f"Registry report formation field · {domicile}" if domicile else "Registry report formation field",
                        "status": row.status,
                    }
                    payloads.append((capture.key, row.registry_identifier, json.dumps(payload, ensure_ascii=False)))
                if offset + len(payloads) > capture.count:
                    raise ValueError("Mississippi capture exceeds its verified count.")
                with self.db:
                    # A duplicate in any batch rolls back both inserts and offset.
                    try:
                        self.db.executemany("INSERT INTO ms_observation VALUES(?,?,?)", payloads)
                    except sqlite3.IntegrityError as exc:
                        raise ValueError("Duplicate business ID within a Mississippi capture.") from exc
                    next_offset = offset + len(payloads)
                    if (
                        self.db.execute(
                            "UPDATE ms_capture SET next_row=? WHERE id=? AND next_row=? AND complete=0",
                            (next_offset, capture.key, offset),
                        ).rowcount
                        != 1
                    ):
                        raise ValueError("Mississippi capture checkpoint changed concurrently.")
                    offset = next_offset
        finally:
            entries.close()
        if offset != capture.count or digest(capture.path) != capture.sha256:
            raise ValueError("Mississippi capture ended short or changed during import.")
        with self.db:
            self.db.execute("UPDATE ms_capture SET complete=1 WHERE id=? AND next_row=?", (capture.key, capture.count))

    def selected(self, captures):
        full = [c for c in captures if c.kind == "official-full"]
        if len(full) > 1:
            raise ValueError("Choose one authoritative Mississippi snapshot for this build.")
        ids = sorted({item.key for item in full or captures})
        if not ids:
            return
        placeholders = ",".join("?" for _ in ids)
        count = self.db.execute(f"SELECT count(*) FROM ms_capture WHERE complete=1 AND id IN ({placeholders})", ids).fetchone()[0]
        if count != len(ids):
            raise ValueError("Cannot publish an incomplete Mississippi capture.")
        query = f"""
            SELECT payload FROM (
              SELECT o.payload,o.business_id,c.kind,
                row_number() OVER (
                  PARTITION BY o.business_id ORDER BY c.priority DESC,c.observed DESC,c.id
                ) AS chosen
              FROM ms_observation AS o JOIN ms_capture AS c ON c.id=o.capture
              WHERE c.id IN ({placeholders})
            ) WHERE chosen=1 ORDER BY kind,business_id
        """
        for (body,) in self.db.execute(query, ids):
            yield json.loads(body)


def summarize(captures, aggregate):
    """Count only union winners, not overlapping extracts or historical aliases."""
    return Counter(row["source"] for row in aggregate.selected(captures))
