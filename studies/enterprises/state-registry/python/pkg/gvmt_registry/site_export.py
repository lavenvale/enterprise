"""Build reviewable, versioned registry evidence for the static civic atlas."""

import argparse
import base64
import gzip
import hashlib
import json
import re
import sqlite3
import tempfile
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

from .api import DATA, STATES
from .mississippi_aggregate import Aggregator, staged_inputs, verified_database
from .models import Record, codec

PAGE_ROWS = 200
PACK_SIZE = 24000


def jsonfile(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def db_records(path):
    connection = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        for (body,) in connection.execute("SELECT payload FROM registry_record ORDER BY state,source_key,record_key"):
            row = codec.structure(json.loads(body), Record)
            yield {
                key: value
                for key, value in {
                    "state": row.state,
                    "source": row.source_key,
                    "record": row.record_key,
                    "charter": row.registry_identifier,
                    "name": row.legal_name,
                    "filing": row.filing_identifier,
                    "type": row.filing_type or row.entity_type,
                    "date": codec.unstructure(row.effective_on or row.filed_on or row.registry_filed_on),
                    "other_charter": row.other_registry_identifier,
                }.items()
                if value is not None
            }
    finally:
        connection.close()


def freeze(db, folder):
    """Freeze the supplied reviewed snapshot, not a new request to the agency."""
    folder.mkdir(parents=True, exist_ok=True)
    packed = gzip.compress(
        b"".join((json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n").encode() for row in db_records(db)), mtime=0
    )
    parts = []
    for offset in range(0, len(packed), PACK_SIZE):
        name = f"part-{offset // PACK_SIZE:03}.b64"
        (folder / name).write_bytes(base64.b64encode(packed[offset : offset + PACK_SIZE]) + b"\n")
        parts.append(name)
    jsonfile(folder / "manifest.json", {"schema": 1, "sha256": hashlib.sha256(packed).hexdigest(), "parts": parts})


def thaw(folder):
    manifest = json.loads((folder / "manifest.json").read_text())
    if manifest["schema"] != 1 or not manifest["parts"]:
        raise ValueError("Unknown registry site snapshot format.")
    if manifest["parts"] != [f"part-{offset:03}.b64" for offset in range(len(manifest["parts"]))]:
        raise ValueError("Invalid snapshot part names.")
    packed = b"".join(base64.b64decode((folder / key).read_bytes().strip(), validate=True) for key in manifest["parts"])
    if hashlib.sha256(packed).hexdigest() != manifest["sha256"]:
        raise ValueError("Registry snapshot checksum mismatch.")
    rows = (json.loads(row) for row in gzip.decompress(packed).splitlines())
    return list(rows)


def mississippi_pages(receipts, output, checkpoint, full, capped):
    # A received full snapshot is authoritative. It must not revive businesses
    # from older partials when the agency no longer includes their IDs.
    captures = [verified_database(full, "official-full")] if full else list(staged_inputs(receipts))
    if capped and not full:
        captures.append(verified_database(capped, "public-capped"))
    with tempfile.TemporaryDirectory() as temporary:
        state_db = checkpoint or Path(temporary) / "mississippi.sqlite"
        state_db.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(state_db)) as connection:
            aggregate = Aggregator(connection)
            for capture in captures:
                aggregate.add(capture)
            counts = Counter()
            pages = defaultdict(list)
            group = []
            current = None

            def flush():
                name = f"ms-{current}-{len(pages['MS:' + current]):03}.json"
                jsonfile(output / name, group)
                pages["MS:" + current].append(name)
                group.clear()

            for row in aggregate.selected(captures):
                if group and (row["source"] != current or len(group) == PAGE_ROWS):
                    flush()
                current = row["source"]
                counts[current] += 1
                group.append(row)
            if group:
                flush()
    return dict(pages), counts


def apply_capture_promotions(sources, promotions):
    """Replace exact prior source cohorts; never add a replacement twice."""
    seen = set()
    for item in promotions:
        state, key = item["state"], item["key"]
        current = [source for source in sources[state] if source["key"] == key]
        expected = item["prior_rows"]
        if (
            state not in STATES
            or (state, key) in seen
            or len(current) != bool(expected)
            or sum(source["rows"] for source in current) != expected
            or type(item["rows"]) is not int
            or item["rows"] < expected
            or re.fullmatch("[a-f0-9]{64}", item["sha256"]) is None
            or not item["evidence"].startswith("https://github.com/lavenvale/")
        ):
            raise ValueError("Capture promotion does not reconcile with the projected source.")
        seen.add((state, key))
        sources[state] = [source for source in sources[state] if source["key"] != key] + [
            {
                "key": key,
                "rows": item["rows"],
                "status": item["status"],
                "source_revision": item["official_revision"],
                "evidence": item["evidence"],
            }
        ]


def export_site(study, output, snapshot_date, *, checkpoint=None, mississippi_full=None, mississippi_capped=None):
    study = study.resolve()
    receipts = study / "receipts"
    core = json.loads((receipts / "ingestion-summary.json").read_text())
    ohio = json.loads((receipts / "ohio-monthly.json").read_text())
    if sum(r["normalized_rows"] for r in core["sources"]) != core["total_normalized_rows"]:
        raise ValueError("Core receipt counts do not reconcile.")
    rows = thaw(study / "site-snapshot")
    by_source = Counter((r["state"], r["source"]) for r in rows)
    expected = Counter({("OH", r["source"]): r["normalized_rows"] for r in ohio["reports"] if r["normalized_rows"]})
    if expected != by_source or len(rows) != ohio["counts"]["registry_record"]:
        raise ValueError("Ohio rows and source receipts do not reconcile.")
    ms_pages, ms_counts = mississippi_pages(receipts, output, checkpoint, mississippi_full, mississippi_capped)
    colorado = json.loads((receipts / "CO-entities-verified.json").read_text())
    sources = defaultdict(list)
    sources["CO"].append({"key": colorado["source"], "rows": colorado["normalized_rows"], "status": colorado["status"]})
    labels = {
        "reviewed-day": "Partial: verified one-day report",
        "public-capped": "Partial: verified public workbook" if mississippi_capped else "Partial: verified filtered workbook",
        "official-full": "Agency-confirmed full export",
    }
    for key, count in ms_counts.items():
        sources["MS"].append({"key": key, "rows": count, "status": labels[key]})
    for item in core["sources"]:
        sources[item["state"]].append(
            {
                "key": item["source"],
                "rows": item["normalized_rows"],
                "status": "Published extract imported" if item["done"] else "Partial import",
            }
        )
    for item in ohio["reports"]:
        sources["OH"].append({"key": item["source"], "rows": item["normalized_rows"], "status": "Monthly report imported"})
    capture_file = receipts / "published-capture-promotions.json"
    if capture_file.is_file():
        apply_capture_promotions(sources, json.loads(capture_file.read_text()))
    states = []
    for code in STATES:
        configured = DATA["states"][code]
        by_key = {item["key"]: item for item in configured.get("sources", [])}
        official = configured.get("official_source") or configured.get("directory_link")
        for source in sources[code]:
            entry = by_key.get(source["key"], {})
            source.update(citation=entry.get("citation", official), coverage=entry.get("coverage", configured.get("coverage", "")))
        states.append(
            {
                "state": code,
                "name": configured["name"],
                "count": sum(s["rows"] for s in sources[code]),
                "directory": official,
                "sources": sources[code],
                "catalog": [
                    {"title": entry["title"], "access": entry["access"], "link": entry["citation"]}
                    for entry in configured.get("sources", [])
                ],
            }
        )
    pages = ms_pages
    groups = defaultdict(list)
    for row in rows:
        groups[(row["state"], row["source"])].append(row)
    for (state, source), group in groups.items():
        paths = []
        for i in range(0, len(group), PAGE_ROWS):
            file = f"{state.lower()}-{source}-{i // PAGE_ROWS:03}.json"
            jsonfile(output / file, group[i : i + PAGE_ROWS])
            paths.append(file)
        pages[f"{state}:{source}"] = paths
    ledger = json.loads((study.parent / "ownership.json").read_text())
    jsonfile(output / "ownership.json", ledger)
    completeness_path = receipts / "completeness-summary.json"
    completeness = json.loads(completeness_path.read_text()) if completeness_path.is_file() else None
    jsonfile(
        output / "index.json",
        {
            "schema": 1,
            "snapshot_date": snapshot_date,
            "states": states,
            "observed_count": sum(state["count"] for state in states),
            "browsable_count": len(rows) + sum(ms_counts.values()),
            "pages": pages,
            "claims": len(ledger["claims"]),
            "completeness": completeness,
            "limitation": "Verified source rows include receipts for full published feeds and partial extracts. Only the browsable subset is hosted here; neither figure counts unique businesses.",
        },
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    modes = p.add_subparsers(dest="action", required=True)
    a = modes.add_parser("freeze")
    a.add_argument("--database", type=Path, required=True)
    a.add_argument("--snapshot", type=Path, required=True)
    b = modes.add_parser("site")
    b.add_argument("--study", type=Path, required=True)
    b.add_argument("--output", type=Path, required=True)
    b.add_argument("--snapshot-date", required=True)
    b.add_argument("--mississippi-checkpoint", type=Path, help="Persistent local SQLite checkpoint; keep outside web assets")
    inputs = b.add_mutually_exclusive_group()
    inputs.add_argument("--mississippi-full", type=Path, help="Verified full agency capture directory (replaces partials)")
    inputs.add_argument("--mississippi-capped", type=Path, help="Verified bounded public-workbook capture directory")
    opts = p.parse_args()
    if opts.action == "freeze":
        freeze(opts.database, opts.snapshot)
    else:
        if opts.mississippi_checkpoint and opts.mississippi_checkpoint.resolve().is_relative_to(opts.output.resolve()):
            p.error("Mississippi checkpoints must be stored outside the web output.")
        export_site(
            opts.study,
            opts.output,
            opts.snapshot_date,
            checkpoint=opts.mississippi_checkpoint,
            mississippi_full=opts.mississippi_full,
            mississippi_capped=opts.mississippi_capped,
        )


if __name__ == "__main__":
    main()
