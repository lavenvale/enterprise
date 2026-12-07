"""Resumable API and authorized-file imports into a registry ledger."""

import csv
import gzip
import hashlib
import io
import json
import time
from datetime import UTC, datetime
from itertools import islice
from pathlib import Path

from attrs import asdict

from .api import UnsupportedAccess
from .models import Access, PageReceipt
from .transport import api_revision, fetch_page


def signature(source):
    return hashlib.sha256(json.dumps(asdict(source), sort_keys=True).encode()).hexdigest()


def verified_checkpoint(store, adapter, source, revision, mode):
    old = store.get_checkpoint(adapter.profile.code, source.key)
    expected = {"mapping": signature(source), "revision": revision, "mode": mode}
    if old and any(old.get(k) != v for k, v in expected.items()):
        raise ValueError("Source revision, mapping, or mode changed. Use a new snapshot database.")
    return old or dict(expected, cursor=None, source_rows=0, accepted=0, rejected=0, done=False)


def save(store, adapter, source, rows, receipt, checkpoint):
    records = [record for row in rows if (record := adapter.project(source, row))]
    result = dict(
        checkpoint,
        cursor=receipt.continuation,
        done=receipt.continuation is None,
        accepted=checkpoint["accepted"] + len(records),
        rejected=checkpoint["rejected"] + len(rows) - len(records),
        source_rows=checkpoint["source_rows"] + len(rows),
    )
    store.record_page(adapter.profile.code, source.key, records, receipt, result)
    return result


def ingest_api(store, adapter, source, page_size=10000, max_pages=None, delay=1.0, *, require_revision=False):
    if source.access is not Access.API:
        raise UnsupportedAccess(f"{source.title}: {source.access}; see {source.citation}")
    if delay < 1 or (max_pages is not None and max_pages < 1):
        raise ValueError("Use ≥1 second between requests and a positive page limit.")
    rev = api_revision(source)
    if require_revision and not rev:
        raise ValueError("A stable publisher revision is required by the scheduled collector.")
    checkpoint = verified_checkpoint(store, adapter, source, rev, "api")
    if checkpoint["done"]:
        if rev is None:
            raise ValueError("No stable provider revision; use a new database for a fresh fetch.")
        return checkpoint
    if checkpoint["source_rows"] and rev is None:
        raise ValueError("Cannot safely resume an API without a provider revision.")
    pages = 0
    while not checkpoint["done"] and (max_pages is None or pages < max_pages):
        rows, receipt = fetch_page(source, page_size, rev, checkpoint["cursor"])
        pages += 1
        if not receipt.continuation and api_revision(source) != rev:
            raise ValueError("Provider changed during pagination; do not treat this as a complete snapshot.")
        checkpoint = save(store, adapter, source, rows, receipt, checkpoint)
        if not checkpoint["done"] and (max_pages is None or pages < max_pages):
            time.sleep(delay)
    return checkpoint


def ingest_csv(store, adapter, source, filename, batch=10000):
    if source.access not in {Access.CSV, Access.API} or not source.fields:
        raise UnsupportedAccess("No verified CSV mapping for this source.")
    if batch < 1:
        raise ValueError("Batch size must be positive.")
    filename = Path(filename)
    digest = hashlib.sha256()
    with filename.open("rb") as stream:
        for block in iter(lambda: stream.read(2**20), b""):
            digest.update(block)
    revision = digest.hexdigest()
    checkpoint = verified_checkpoint(store, adapter, source, revision, "csv")
    if checkpoint["done"]:
        return checkpoint
    with filename.open(encoding=source.encoding, newline="") as f:
        data = csv.DictReader(f, delimiter=source.delimiter)
        if not data.fieldnames or not set(source.fields.values()) <= set(data.fieldnames):
            raise ValueError("CSV header does not match the official mapped schema.")
        for _ in islice(data, checkpoint["source_rows"]):
            pass
        while not checkpoint["done"]:
            rows = list(islice(data, batch))
            offset = checkpoint["source_rows"]
            cursor = str(offset + len(rows)) if len(rows) == batch else None
            receipt = PageReceipt(
                endpoint=f"{source.url or source.citation}#rows={offset}:{offset + len(rows)}",
                fetched_at=datetime.now(UTC),
                sha256=revision,
                source_rows=len(rows),
                source_revision=revision,
                continuation=cursor,
                status="page" if cursor else "exhausted",
            )
            checkpoint = save(store, adapter, source, rows, receipt, checkpoint)
    return checkpoint


def ingest_shards(store, adapter, source, manifest):
    """Import a pinned, checksum-verified projected export, including partial snapshots."""
    path = Path(manifest)
    data = json.loads(path.read_text())
    checkpoint = verified_checkpoint(store, adapter, source, data["version"], "csv_shards")
    if checkpoint["source_rows"] > data["imported_rows"]:
        raise ValueError("Manifest is shorter than the stored checkpoint.")
    totals = 0
    for part in data["parts"]:
        shard = Path(part["file"])
        if shard.name != part["file"]:
            raise ValueError("Expected a local shard filename.")
        totals += part["rows"]
        if totals <= checkpoint["source_rows"]:
            continue
        if totals - part["rows"] != checkpoint["source_rows"]:
            raise ValueError("Manifest does not align to a verified page boundary.")
        with gzip.open(path.parent / shard, "rb") as compressed:
            block = compressed.read(64_000_001)
        if len(block) > 64_000_000 or hashlib.sha256(block).hexdigest() != part["csv_sha256"]:
            raise ValueError("Projected page exceeds bounds or fails its checksum.")
        reader = csv.DictReader(io.StringIO(block.decode("utf-8-sig"), newline=""))
        if not reader.fieldnames or not set(source.fields.values()) <= set(reader.fieldnames):
            raise ValueError("Projected page fields do not match adapter.")
        rows = list(reader)
        if len(rows) != part["rows"]:
            raise ValueError("Projected page row count mismatch.")
        complete = bool(data["complete"] and totals == data["expected_rows"])
        receipt = PageReceipt(
            endpoint=part["url"],
            fetched_at=datetime.now(UTC),
            sha256=part["csv_sha256"],
            source_rows=len(rows),
            source_revision=data["version"],
            continuation=None if complete else str(totals),
            status="exhausted" if complete else "page",
        )
        checkpoint = save(store, adapter, source, rows, receipt, checkpoint)
    if totals != data["imported_rows"]:
        raise ValueError("Projected manifest totals do not match.")
    return checkpoint
