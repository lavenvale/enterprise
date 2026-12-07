"""Capture Colorado's public entity master and verify it against the publisher's count."""

import csv
import gzip
import hashlib
import json
import shutil
import sys
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from gvmt_registry import get_adapter
from gvmt_registry.ingest import ingest_csv
from gvmt_registry.store import Store
from gvmt_registry.transport import NoRedirect, read

BASE = "https://data.colorado.gov/resource/4ykn-tg5h"


def provider_count():
    args = urlencode({"$select": "count(*)"})
    return int(json.loads(read(f"{BASE}.json?{args}"))[0]["count"])


def version():
    return json.loads(read("https://data.colorado.gov/api/views/4ykn-tg5h.json"))["rowsUpdatedAt"]


def main(output):
    adapter = get_adapter("CO")
    source = adapter.source("entities")
    start_version = version()
    expected = provider_count()
    fields = ",".join(source.fields.values())
    query = urlencode({"$select": fields, "$order": "entityid", "$limit": max(3_200_000, expected + 1)})
    url = f"{BASE}.csv?{query}"
    raw = output / "projected.csv"
    request = Request(url, headers={"User-Agent": "Lavenvale public registry research/1.0", "Accept": "text/csv"})
    with build_opener(NoRedirect).open(request, timeout=300) as response, raw.open("wb") as out:
        shutil.copyfileobj(response, out, length=2**20)
    with raw.open(encoding="utf-8-sig", newline="") as stream:
        actual = sum(1 for _ in csv.DictReader(stream))
    end_count = provider_count()
    end_version = version()
    if expected != actual or expected != end_count or end_version != start_version:
        raise ValueError(
            f"Colorado export mismatch: projected={actual}, before={expected}, after={end_count}, versions={start_version}/{end_version}."
        )
    db = output / "colorado.sqlite"
    store = Store.sqlite(db)
    try:
        imported = ingest_csv(store, adapter, source, raw)
        counts = store.counts()
        if counts["registry_record"] != expected or store.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise ValueError("Colorado database does not match the official row count.")
    finally:
        store.connection.close()
    with db.open("rb") as source_db, gzip.open(output / "colorado.sqlite.gz", "wb", compresslevel=4) as compressed:
        shutil.copyfileobj(source_db, compressed, length=2**20)
    with raw.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    report = dict(
        state="CO",
        publisher=source.citation,
        provider_revision=start_version,
        exact_projection=url,
        source_sha256=sha,
        rows=expected,
        import_receipt=imported,
        coverage="Complete for the published Colorado entity master extract, not all filing images or ownership.",
    )
    (output / "colorado-evidence.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
