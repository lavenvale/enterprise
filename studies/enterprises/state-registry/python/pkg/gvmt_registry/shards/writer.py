"""Pack an explicitly approved public registry stream from an existing SQLite ledger."""

import argparse
import json
import os
import re
import sqlite3
import tempfile
from contextlib import closing
from datetime import date
from hashlib import sha256
from itertools import chain, islice
from pathlib import Path

from gvmt_registry.api import get_adapter
from gvmt_registry.ingest import signature
from gvmt_registry.models import Access

from . import SCHEMA_VERSION

MAX_SHARD_ROWS = 50_000
MAX_SHARD_BYTES = 32 << 20
SHARD_SCHEMA = """
CREATE TABLE registration(
    source_key TEXT PRIMARY KEY,
    registry_identifier TEXT NOT NULL,
    legal_name TEXT,
    entity_type TEXT,
    status TEXT,
    reported_formation_on TEXT
) WITHOUT ROWID;
CREATE INDEX registration_identifier ON registration(registry_identifier);
"""
SCOPE_SCHEMA = """
CREATE TABLE IF NOT EXISTS scope(
    state TEXT NOT NULL, source TEXT NOT NULL, revision TEXT NOT NULL, kind TEXT NOT NULL,
    row_count INTEGER NOT NULL CHECK(row_count >= 0), shard_count INTEGER NOT NULL CHECK(shard_count >= 0),
    exhausted INTEGER NOT NULL CHECK(exhausted IN (0,1)),
    PRIMARY KEY(state,source,revision,kind)
) WITHOUT ROWID
"""
CATALOG_SCHEMA = """
CREATE TABLE IF NOT EXISTS shard(
    schema_version INTEGER NOT NULL CHECK(schema_version = 1),
    state TEXT NOT NULL, source TEXT NOT NULL, revision TEXT NOT NULL, kind TEXT NOT NULL,
    ordinal INTEGER NOT NULL CHECK(ordinal >= 0), path TEXT NOT NULL UNIQUE, sha256 TEXT NOT NULL,
    row_count INTEGER NOT NULL CHECK(row_count BETWEEN 1 AND 50000), first_key TEXT NOT NULL, last_key TEXT NOT NULL,
    exhausted INTEGER NOT NULL CHECK(exhausted IN (0,1)),
    PRIMARY KEY(state,source,revision,kind,ordinal),
    FOREIGN KEY(state,source,revision,kind) REFERENCES scope(state,source,revision,kind)
) WITHOUT ROWID
"""
SCOPE_FILTER = "state=? AND source=? AND revision=? AND kind=?"


def file_digest(path):
    with path.open("rb") as stream:
        digest = sha256()
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
        return digest.hexdigest()


def safe_field(record, name, length, *, required=False, fold_layout=False):
    field = record.get(name)
    if field is None and not required:
        return None
    if fold_layout and isinstance(field, str):
        field = re.sub(r"[\t\r\n]+", " ", field)
    if not isinstance(field, str) or not field or len(field) > length or any(ord(c) < 32 or ord(c) == 127 for c in field):
        raise ValueError(f"Invalid projected {name}; refusing the input scope.")
    return field


def project(rows, state, source, spec):
    for ordinal, (payload,) in enumerate(rows):
        record = json.loads(payload)
        if (
            not isinstance(record, dict)
            or record.get("state") != state
            or record.get("source_key") != source
            or record.get("kind") != spec.kind.value
            or record.get("namespace") not in (None, spec.namespace)
            or record.get("schema_version", 1) != 1
        ):
            raise ValueError("A ledger row does not match its pinned publication scope.")
        formation = safe_field(record, "registry_reported_formation_on", 10)
        if formation:
            try:
                if date.fromisoformat(formation).isoformat() != formation:
                    raise ValueError
            except ValueError:
                raise ValueError("A projected date must use YYYY-MM-DD.") from None
        yield (
            f"{ordinal:020d}",
            safe_field(record, "registry_identifier", 256, required=True),
            safe_field(record, "legal_name", 4096, fold_layout=True),
            safe_field(record, "entity_type", 256),
            safe_field(record, "status", 256),
            formation,
        )


def write_shard(path, rows):
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("PRAGMA page_size=4096")
        conn.execute("PRAGMA journal_mode=DELETE")
        conn.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        conn.executescript(SHARD_SCHEMA)
        bound = [0, None, None]

        def track():
            for row in rows:
                if bound[0] == 0:
                    bound[1] = row[0]
                bound[0] += 1
                bound[2] = row[0]
                yield row

        conn.executemany("INSERT INTO registration VALUES (?,?,?,?,?,?)", track())
        if conn.execute("PRAGMA quick_check").fetchone() != ("ok",):
            raise RuntimeError("SQLite shard failed integrity verification.")
        return tuple(bound)


def checked_path(root, relative):
    target = root.joinpath(relative)
    for parent in (target, *target.parents):
        if parent == root:
            break
        if parent.is_symlink():
            raise ValueError("Pack paths cannot traverse symlinks.")
    return target


def catalog(path):
    conn = sqlite3.connect(path, timeout=30, isolation_level=None)
    try:
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("BEGIN IMMEDIATE")
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, SCHEMA_VERSION) or (
            version == 0 and conn.execute("SELECT 1 FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchone()
        ):
            raise ValueError("Refusing incompatible SQLite catalog.")
        conn.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        conn.execute(SCOPE_SCHEMA)
        conn.execute(CATALOG_SCHEMA)
        return conn
    except BaseException:
        conn.close()
        raise


def commit_scope(output, scope, total, exhausted, descriptors, temp):
    with closing(catalog(checked_path(output, "catalog.sqlite"))) as conn:
        old_scope = conn.execute(f"SELECT row_count,shard_count,exhausted FROM scope WHERE {SCOPE_FILTER}", scope).fetchone()
        existing = conn.execute(f"SELECT * FROM shard WHERE {SCOPE_FILTER} ORDER BY ordinal", scope).fetchall()
        new_scope = (total, len(descriptors), exhausted)
        if old_scope is not None and (old_scope != new_scope or existing != descriptors):
            raise ValueError("The same publisher revision already has different content in this pack set.")
        # Immutable content paths become visible first; the catalog transaction
        # publishes all references together. An interrupted transfer cannot
        # register new partial coverage or replace a previously indexed shard.
        for row in descriptors:
            ordinal, relative, digest = row[5:8]
            destination = checked_path(output, relative)
            destination.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.link(temp / f"{ordinal:06d}.sqlite", destination)
            except FileExistsError:
                if destination.is_symlink() or file_digest(destination) != digest:
                    raise ValueError("Existing shard differs from the expected content digest.") from None
        if old_scope is None:
            conn.execute("INSERT INTO scope VALUES (?,?,?,?,?,?,?)", (*scope, *new_scope))
            conn.executemany("INSERT INTO shard VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", descriptors)
        conn.commit()


def input_scope(connection, state, source, revision, spec):
    if connection.execute("SELECT value FROM meta WHERE key='schema_version'").fetchone() != ("1",):
        raise ValueError("Input is not the version-1 normalized registry ledger.")
    item = connection.execute("SELECT payload FROM checkpoint WHERE state=? AND source_key=?", (state, source)).fetchone()
    checkpoint = json.loads(item[0]) if item else {}
    if (
        checkpoint.get("revision") != revision
        or checkpoint.get("mapping") != signature(spec)
        or checkpoint.get("mode") not in {"api", "csv", "csv_shards"}
        or type(checkpoint.get("done")) is not bool
        or type(checkpoint.get("accepted")) is not int
        or checkpoint["accepted"] < 0
    ):
        raise ValueError("A matching verified source checkpoint is required.")
    return checkpoint


def pack(database, output, *, state, source, revision, rows_per_shard=MAX_SHARD_ROWS, public_approved=False):
    """Publish local, deterministic shards only for an approved normalized scope."""
    if not public_approved:
        raise ValueError("Explicit publication approval for this public source revision is required.")
    if not isinstance(state, str) or not re.fullmatch(r"[A-Z]{2}", state) or state == "MS":
        raise ValueError("Use a supported state code; Mississippi is excluded.")
    safe_field({"source": source}, "source", 64, required=True)
    safe_field({"revision": revision}, "revision", 256, required=True)
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,62}[a-z0-9])?", source):
        raise ValueError("Use the exact catalog source key.")
    if type(rows_per_shard) is not int or not 1 <= rows_per_shard <= MAX_SHARD_ROWS:
        raise ValueError(f"Shard row limit must be between 1 and {MAX_SHARD_ROWS}.")
    spec = get_adapter(state).source(source)
    if spec.access not in {Access.API, Access.CSV} or not spec.fields or spec.namespace == "comptroller-franchise":
        raise ValueError("Only an approved public registry source with a verified mapping can be packed.")
    database = Path(database).resolve()
    output = Path(output)
    if output.is_symlink():
        raise ValueError("Pack root cannot be a symlink.")
    output = output.resolve()
    if database.is_relative_to(output):
        raise ValueError("Place the private input ledger outside the publishable pack directory.")
    output.mkdir(parents=True, exist_ok=True)
    scope = (state, source, revision, spec.kind.value)
    revision_path = sha256(json.dumps(scope, separators=(",", ":")).encode()).hexdigest()
    descriptors = []
    total = 0
    with (
        tempfile.TemporaryDirectory(prefix=".pack-", dir=output) as scratch,
        closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as conn,
    ):
        conn.execute("PRAGMA query_only=ON")
        conn.execute("BEGIN")
        checkpoint = input_scope(conn, state, source, revision, spec)
        exhausted = int(checkpoint["done"])
        cursor = conn.execute(
            "SELECT payload FROM registry_record WHERE state=? AND source_key=? ORDER BY record_key", (state, source)
        )
        rows = project(cursor, state, source, spec)
        temp = Path(scratch)
        for ordinal, first in enumerate(iter(lambda: next(rows, None), None)):
            stage = temp / f"{ordinal:06d}.sqlite"
            count, first_key, last_key = write_shard(stage, chain((first,), islice(rows, rows_per_shard - 1)))
            if stage.stat().st_size > MAX_SHARD_BYTES:
                raise ValueError("A shard exceeds 32 MiB; use a smaller fixed row limit.")
            digest = file_digest(stage)
            relative = f"shards/{state}/{source}/{revision_path}/{ordinal:06d}-{digest}.sqlite"
            descriptors.append((SCHEMA_VERSION, *scope, ordinal, relative, digest, count, first_key, last_key, exhausted))
            total += count
        if total > checkpoint["accepted"] or (not total and checkpoint["accepted"]):
            raise ValueError("Ledger record count disagrees with the accepted checkpoint.")
        commit_scope(output, scope, total, exhausted, descriptors, temp)
    return {
        "schema_version": SCHEMA_VERSION, "state": state, "source": source, "revision": revision,
        "kind": spec.kind.value, "rows": total, "shards": len(descriptors), "exhausted": bool(exhausted),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--state", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--rows-per-shard", type=int, default=MAX_SHARD_ROWS)
    parser.add_argument("--approved-public-source", action="store_true",
                        help="Confirm review of this exact source, revision, fields, and intended publication audience.")
    args = parser.parse_args()
    result = pack(args.database, args.output, state=args.state, source=args.source, revision=args.revision,
                  rows_per_shard=args.rows_per_shard, public_approved=args.approved_public_source)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
