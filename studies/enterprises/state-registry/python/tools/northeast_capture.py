"""Capture a complete published Northeast Socrata projection into a clean ledger."""

import argparse
import gzip
import hashlib
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode

import projected_socrata
from gvmt_registry import get_adapter
from gvmt_registry.ingest import ingest_shards
from gvmt_registry.store import Store

SOURCES = {"CT-master": ("CT", "entities"), "NY-active": ("NY", "active"), "PA-active": ("PA", "active")}
PAGE_SIZE = 50_000
MAX_PAGES = 160


def capture(key: str, output: Path) -> None:
    code, source_key = SOURCES[key]
    adapter = get_adapter(code)
    source = adapter.source(source_key)
    output.mkdir(parents=True)
    projections = output / "projections"
    started = datetime.now(UTC)
    projected_socrata.download(key, projections, PAGE_SIZE, MAX_PAGES)
    manifest_path = projections / key / "receipt.json"
    manifest = json.loads(manifest_path.read_text())
    expected = manifest["expected_rows"]
    if not manifest["complete"] or expected < 1 or manifest["imported_rows"] != expected:
        raise RuntimeError(f"{key}: projected {manifest['imported_rows']}/{expected} rows; refusing to publish an incomplete feed")
    host, identifier, _, _, coverage = projected_socrata.SOURCES[key]
    count_url = f"{host}/resource/{identifier}.json?{urlencode({'$select': 'count(*)'})}"
    raw_count, revision = projected_socrata.fetch(count_url)
    if revision != manifest["version"] or int(json.loads(raw_count)[0]["count"]) != expected:
        raise RuntimeError(f"{key}: publisher count or version changed after projection")

    db = output / "registry.sqlite"
    ledger = Store.sqlite(db)
    try:
        imported = ingest_shards(ledger, adapter, source, manifest_path)
        count = ledger.counts()["registry_record"]
        if (
            not imported["done"]
            or imported["source_rows"] != expected
            or imported["accepted"] != expected
            or imported["rejected"] != 0
            or count != expected
            or ledger.execute("PRAGMA quick_check").fetchone()[0] != "ok"
        ):
            raise RuntimeError(f"{key}: import does not reconcile: expected={expected}, SQLite={count}, receipt={imported}")
    finally:
        ledger.connection.close()

    archive = output / "registry.sqlite.gz"
    with db.open("rb") as payload, archive.open("wb") as compressed_file:
        with gzip.GzipFile(fileobj=compressed_file, mode="wb", mtime=0, compresslevel=4) as compressed:
            shutil.copyfileobj(payload, compressed, length=2**20)
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    shutil.copyfile(manifest_path, output / "source-receipt.json")
    evidence = {
        "state": code,
        "source": source_key,
        "publisher": manifest["dataset"],
        "publisher_revision": revision,
        "publisher_count_endpoint": count_url,
        "started_at_utc": started.isoformat(),
        "finished_at_utc": datetime.now(UTC).isoformat(),
        "normalized_rows": count,
        "compressed_sqlite_sha256": digest,
        "import_receipt": imported,
        "coverage": coverage,
        "scope": "Complete published source projection only; excludes filing images and ownership.",
        "accounting": "Supersedes an earlier partial of this same state and source; do not add both to totals.",
    }
    (output / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(f"{key}: verified {count:,} normalized rows; revision {revision}; archive SHA-256 {digest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", choices=sorted(SOURCES))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    capture(args.source, args.output)
