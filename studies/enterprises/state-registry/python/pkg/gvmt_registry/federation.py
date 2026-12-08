"""Read a local, immutable registry shard set without attaching databases."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import sqlite3
from collections import defaultdict, deque
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from itertools import islice
from pathlib import Path, PurePosixPath

SCHEMA = 1
KINDS = ("registration", "filing_index_event", "merger_index_event", "relationship")
KEY = re.compile(r"[0-9]{20}")
STATE = re.compile(r"[A-Z]{2}")
SHA = re.compile(r"[0-9a-f]{64}")
SCOPE_FIELDS = ("state", "source", "revision", "kind", "row_count", "shard_count", "exhausted")
SHARD_FIELDS = ("state", "source", "revision", "kind", "ordinal", "path", "sha256", "row_count", "first_key", "last_key")
REG_FIELDS = ("source_key", "registry_identifier", "legal_name", "entity_type", "status", "reported_formation_on")
REL_FIELDS = (
    "source_key", "from_state", "from_source", "from_identifier", "to_state", "to_source", "to_identifier",
    "relation_type", "evidence_ref", "observed_on",
)


class FederationError(ValueError):
    """Catalog or selected shard cannot safely answer the query."""


@dataclass(frozen=True, order=True)
class Entity:
    state: str
    source: str
    identifier: str

    def __post_init__(self):
        if not STATE.fullmatch(self.state) or not self.source.strip() or not self.identifier.strip():
            raise FederationError("entity requires an uppercase state and exact source and publisher identifier")


@dataclass(frozen=True)
class Filters:
    state: str | None = None
    source: str | None = None
    revision: str | None = None
    kind: str = "registration"
    identifier: str | None = None
    name_prefix: str | None = None


@dataclass(frozen=True)
class Scope:
    state: str
    source: str
    revision: str
    kind: str
    row_count: int
    shard_count: int
    exhausted: bool

    def key(self):
        return (self.state, self.source, self.revision, self.kind)


@dataclass(frozen=True)
class Shard:
    state: str
    source: str
    revision: str
    kind: str
    ordinal: int
    path: str
    sha256: str
    row_count: int
    first_key: str
    last_key: str

    def scope(self):
        return (self.state, self.source, self.revision, self.kind)

    def key(self):
        return (*self.scope(), self.ordinal)


@dataclass(frozen=True)
class Page:
    records: tuple[dict, ...]
    scopes: tuple[Scope, ...]
    next_cursor: str | None

    @property
    def coverage(self):
        if not self.scopes:
            return "unindexed"
        return "indexed_complete" if all(scope.exhausted for scope in self.scopes) else "indexed_partial"


@dataclass(frozen=True)
class Traversal:
    records: tuple[dict, ...]
    scopes: tuple[Scope, ...]
    truncated: bool

    @property
    def coverage(self):
        return Page((), self.scopes, None).coverage


def _positive(value, limit):
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= limit:
        raise FederationError(f"limit must be between 1 and {limit}")


def _fingerprint(path):
    info = path.stat()
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _table(db, name, fields, primary_key):
    entry = db.execute("SELECT type, sql FROM sqlite_schema WHERE name = ?", (name,)).fetchone()
    if not entry or entry[0] != "table" or not re.match(r"CREATE\s+TABLE\b", entry[1] or "", re.I):
        raise FederationError(f"invalid or missing table: {name}")
    columns = {row[1]: row for row in db.execute(f'PRAGMA table_info("{name}")')}
    actual_key = tuple(r[1] for r in sorted(columns.values(), key=lambda r: r[5]) if r[5])
    if not set(fields).issubset(columns) or actual_key != primary_key:
        raise FederationError(f"invalid column contract: {name}")


@contextmanager
def _database(path, *, integrity=True):
    db = None
    try:
        if any(path.with_name(path.name + suffix).exists() for suffix in ("-wal", "-journal")):
            raise FederationError(f"database snapshot has an active sidecar: {path.name}")
        db = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA query_only=ON")
        if db.execute("PRAGMA user_version").fetchone()[0] != SCHEMA:
            raise FederationError(f"unsupported schema version: {path.name}")
        if integrity and [row[0] for row in db.execute("PRAGMA quick_check")] != ["ok"]:
            raise FederationError(f"SQLite integrity check failed: {path.name}")
        yield db
    except (OSError, sqlite3.Error) as error:
        raise FederationError(f"cannot read SQLite snapshot {path.name}: {error}") from error
    finally:
        if db is not None:
            db.close()


def _signature(filters, scopes, shards):
    value = (SCHEMA, asdict(filters), [asdict(row) for row in scopes], [asdict(row) for row in shards])
    raw = json.dumps(value, ensure_ascii=True, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


def _encode(signature, key):
    return base64.urlsafe_b64encode(json.dumps([signature, key], separators=(",", ":")).encode()).decode().rstrip("=")


def _decode(cursor, signature):
    if cursor is None:
        return None
    if not isinstance(cursor, str) or len(cursor) > 8192 or not re.fullmatch(r"[A-Za-z0-9_-]+", cursor):
        raise FederationError("invalid cursor")
    try:
        saved, key = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
    except (binascii.Error, UnicodeError, ValueError, TypeError) as error:
        raise FederationError("invalid cursor") from error
    if saved != signature:
        raise FederationError("cursor is for a different query or catalog snapshot")
    if (
        not isinstance(key, list) or len(key) != 6 or not all(isinstance(x, str) for x in [*key[:4], key[5]])
        or type(key[4]) is not int or key[4] < 0 or not KEY.fullmatch(key[5])
    ):
        raise FederationError("invalid cursor key")
    return tuple(key)


class Federation:
    """A catalog rooted at its filesystem parent. No remote calls or writable connections."""

    def __init__(self, catalog: Path | str):
        unresolved = Path(catalog).absolute()
        try:
            self.catalog = unresolved.resolve(strict=True)
            if unresolved.is_symlink() or not self.catalog.is_file():
                raise FederationError("catalog must be a regular local SQLite file, not a symlink")
        except OSError as error:
            raise FederationError(f"cannot locate catalog: {unresolved.name}") from error
        self.root = self.catalog.parent
        self._validated = {}

    def _manifest(self, filters):
        if filters.kind not in KINDS:
            raise FederationError("unknown record kind")
        if filters.state is not None and not STATE.fullmatch(filters.state):
            raise FederationError("filter state must be an uppercase two-letter code")
        field_values = {"state": filters.state, "source": filters.source, "revision": filters.revision, "kind": filters.kind}
        clauses = " AND ".join(f"{field}=?" for field, value in field_values.items() if value is not None)
        values = tuple(value for value in field_values.values() if value is not None)
        try:
            token = _fingerprint(self.catalog)
        except OSError as error:
            raise FederationError("cannot read catalog metadata") from error
        with _database(self.catalog) as db:
            _table(db, "scope", SCOPE_FIELDS, SCOPE_FIELDS[:4])
            _table(db, "shard", (*SHARD_FIELDS, "schema_version", "exhausted"), SHARD_FIELDS[:5])
            rows = db.execute(f"SELECT {','.join(SCOPE_FIELDS)} FROM scope WHERE {clauses}", values)
            scopes = []
            for row in rows:
                state, source, revision, kind, count, total, exhausted = row
                if (
                    not isinstance(state, str) or not STATE.fullmatch(state) or not isinstance(source, str) or not source
                    or not isinstance(revision, str) or not revision or kind not in KINDS
                    or type(count) is not int or count < 0 or type(total) is not int or total < 0 or exhausted not in (0, 1)
                ):
                    raise FederationError("invalid scope metadata")
                scopes.append(Scope(state, source, revision, kind, count, total, bool(exhausted)))
            descriptors = db.execute(
                f"SELECT {','.join(SHARD_FIELDS)},schema_version,exhausted FROM shard WHERE {clauses}", values
            ).fetchall()
        try:
            if token != _fingerprint(self.catalog):
                raise FederationError("catalog changed during query; retry from the first page")
        except OSError as error:
            raise FederationError("catalog became unavailable during query") from error

        indexed = {}
        streams = {}
        for scope in sorted(scopes, key=Scope.key):
            stream = (scope.state, scope.source, scope.kind)
            if stream in streams:
                raise FederationError(f"multiple revisions for {scope.state}/{scope.source}/{scope.kind}; select a revision")
            streams[stream] = scope.revision
            indexed[scope.key()] = scope

        grouped = defaultdict(list)
        for row in descriptors:
            shard = Shard(*tuple(row)[:-2])
            scope = indexed.get(shard.scope())
            if not scope or row["schema_version"] != SCHEMA or row["exhausted"] != scope.exhausted:
                raise FederationError("orphaned shard or mismatched scope metadata")
            if (
                type(shard.ordinal) is not int or shard.ordinal < 0 or type(shard.row_count) is not int or shard.row_count < 1
                or not isinstance(shard.sha256, str) or not SHA.fullmatch(shard.sha256)
                or not all(isinstance(k, str) and KEY.fullmatch(k) for k in (shard.first_key, shard.last_key))
                or shard.first_key > shard.last_key
            ):
                raise FederationError("invalid shard key range or count")
            self._relative(shard.path, shard.state)
            grouped[scope.key()].append(shard)

        shards = []
        for scope in indexed.values():
            chunks = sorted(grouped.get(scope.key(), []), key=Shard.key)
            if len(chunks) != scope.shard_count or sum(s.row_count for s in chunks) != scope.row_count:
                raise FederationError(f"shard and scope totals disagree: {scope.state}/{scope.source}")
            for i, shard in enumerate(chunks):
                if shard.ordinal != i or i and chunks[i - 1].last_key >= shard.first_key:
                    raise FederationError(f"overlapping or out-of-order shards: {scope.state}/{scope.source}")
            shards.extend(chunks)
        return tuple(indexed.values()), tuple(shards)

    @staticmethod
    def _relative(value, state):
        if not isinstance(value, str) or not value.isascii() or re.search(r"[^A-Za-z0-9_./-]", value):
            raise FederationError("invalid shard path")
        relative = PurePosixPath(value)
        if (
            relative.is_absolute() or ".." in relative.parts or str(relative) != value
            or relative.parts[:2] != ("shards", state) or len(relative.parts) < 3 or relative.suffix != ".sqlite"
        ):
            raise FederationError(f"unsafe shard path: {value}")
        return relative

    def _path(self, shard):
        path = self.root.joinpath(*self._relative(shard.path, shard.state).parts)
        try:
            if path.resolve(strict=True) != path or not path.is_file():
                raise FederationError(f"shard is not a regular file beneath the catalog: {shard.path}")
            return path
        except OSError as error:
            raise FederationError(f"catalog references a missing or inaccessible shard: {shard.path}") from error

    @contextmanager
    def _verified(self, shard, table, fields):
        path = self._path(shard)
        try:
            token = _fingerprint(path)
            key = (shard, token)
            known = key in self._validated
            if not known and _digest(path) != shard.sha256:
                raise FederationError(f"shard checksum mismatch: {shard.path}")
            if token != _fingerprint(path):
                raise FederationError(f"shard changed during verification: {shard.path}")
            with _database(path, integrity=not known) as db:
                _table(db, table, fields, ("source_key",))
                if not known:
                    count, first, last = db.execute(
                        f"SELECT count(*),min(source_key),max(source_key) FROM {table}"
                    ).fetchone()
                    if (count, first, last) != (shard.row_count, shard.first_key, shard.last_key):
                        raise FederationError(f"shard key range or count disagrees with catalog: {shard.path}")
                    self._validated[key] = True
                try:
                    yield db
                finally:
                    if token != _fingerprint(path):
                        raise FederationError(f"shard changed during query: {shard.path}")
        except OSError as error:
            raise FederationError(f"cannot verify shard: {shard.path}") from error

    def _records(self, shards, table, fields, after, where="", values=()):
        # The manifest has disjoint, sorted key ranges within each scope. Sorted
        # concatenation is the k-way merge for this key; a shard is opened only
        # when its range is reached, never SQLite-attached or globally loaded.
        for shard in shards:
            prefix = shard.key()
            if after is not None and (prefix < after[:-1] or (prefix == after[:-1] and shard.last_key <= after[-1])):
                continue
            local_clauses = [where] if where else []
            local_values = list(values)
            if after is not None and prefix == after[:-1]:
                local_clauses.append("source_key > ?")
                local_values.append(after[-1])
            pred = f" WHERE {' AND '.join(local_clauses)}" if local_clauses else ""
            with self._verified(shard, table, fields) as db:
                for row in db.execute(f"SELECT {','.join(fields)} FROM {table}{pred} ORDER BY source_key", local_values):
                    row = dict(row)
                    if not isinstance(row["source_key"], str) or not KEY.fullmatch(row["source_key"]):
                        raise FederationError(f"invalid row key: {shard.path}")
                    provenance = dict(state=shard.state, source=shard.source, revision=shard.revision, kind=shard.kind,
                                      shard=shard.path, sha256=shard.sha256, source_key=row["source_key"])
                    yield (*prefix, row["source_key"]), {**row, "provenance": provenance}

    def page(self, filters: Filters = Filters(), *, limit: int = 100, cursor: str | None = None) -> Page:
        """Stable opaque cursors are bound to filters and the selected snapshot metadata."""
        _positive(limit, 1000)
        if filters.kind == "relationship":
            raise FederationError("use traverse() for relationship evidence")
        scopes, shards = self._manifest(filters)
        signature = _signature(filters, scopes, shards)
        after = _decode(cursor, signature)
        where, params = [], []
        if filters.identifier is not None:
            where.append("registry_identifier = ?")
            params.append(filters.identifier)
        if filters.name_prefix is not None:
            # substr uses a literal prefix: no SQL wildcard or normalization of legal names.
            where.append("substr(legal_name,1,length(?)) = ?")
            params.extend([filters.name_prefix, filters.name_prefix])
        iterator = self._records(shards, "registration", REG_FIELDS, after, " AND ".join(where), tuple(params))
        try:
            rows = list(islice(iterator, limit + 1))
        finally:
            iterator.close()
        next_cursor = _encode(signature, rows[limit - 1][0]) if len(rows) > limit else None
        return Page(tuple(row for _, row in rows[:limit]), scopes, next_cursor)

    def traverse(self, origin: Entity, *, revision: str | None = None, max_hops: int = 1, max_edges: int = 100) -> Traversal:
        """Bounded breadth-first walk over explicitly published directed evidence."""
        _positive(max_hops, 3)
        _positive(max_edges, 1000)
        scopes, shards = self._manifest(Filters(kind="relationship", revision=revision))
        todo = deque([(origin, 0)])
        seen = {origin}
        edge_keys = set()
        results = []
        predicate = "((from_state=? AND from_source=? AND from_identifier=?) OR (to_state=? AND to_source=? AND to_identifier=?))"
        while todo:
            entity, depth = todo.popleft()
            if depth >= max_hops:
                continue
            anchor = (entity.state, entity.source, entity.identifier)
            iterator = self._records(shards, "relationship", REL_FIELDS, None, predicate, anchor * 2)
            try:
                for key, row in iterator:
                    if key in edge_keys:
                        continue
                    if len(results) == max_edges:
                        return Traversal(tuple(results), scopes, True)
                    edge_keys.add(key)
                    if not isinstance(row["evidence_ref"], str) or not row["evidence_ref"].strip():
                        raise FederationError("published relationship is missing its evidence reference")
                    source = Entity(row["from_state"], row["from_source"], row["from_identifier"])
                    target = Entity(row["to_state"], row["to_source"], row["to_identifier"])
                    neighbor = target if source == entity else source
                    results.append({**row, "hop": depth + 1})
                    if neighbor not in seen:
                        seen.add(neighbor)
                        todo.append((neighbor, depth+1))
            finally:
                iterator.close()
        return Traversal(tuple(results), scopes, False)
