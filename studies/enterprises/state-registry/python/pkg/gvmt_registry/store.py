"""SQLite and PostgreSQL adapters with the same ledger contract."""

import json
import sqlite3

from .models import (
    SCHEMA_VERSION,
    CorporateEvent,
    PageReceipt,
    Record,
    Relationship,
    codec,
)

# The SQL schema stores validated versioned payloads and indexes hot join keys.
DDL = [
    "CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)",
    """CREATE TABLE IF NOT EXISTS registry_record(
       state TEXT NOT NULL, source_key TEXT NOT NULL, record_key TEXT NOT NULL,
       entity_key TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(state,source_key,record_key))""",
    """CREATE TABLE IF NOT EXISTS receipt(
       state TEXT NOT NULL, source_key TEXT NOT NULL, endpoint TEXT NOT NULL,
       sha256 TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(state,source_key,endpoint,sha256))""",
    """CREATE TABLE IF NOT EXISTS checkpoint(
       state TEXT NOT NULL, source_key TEXT NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(state,source_key))""",
    """CREATE TABLE IF NOT EXISTS ownership(
       assertion_id TEXT PRIMARY KEY, owner TEXT NOT NULL, subject TEXT NOT NULL, observed_on TEXT NOT NULL, payload TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS corporate_event(
       event_id TEXT PRIMARY KEY, predecessor TEXT NOT NULL, successor TEXT NOT NULL, event_on TEXT NOT NULL, payload TEXT NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS event_predecessor ON corporate_event(predecessor,event_on)",
    "CREATE INDEX IF NOT EXISTS event_successor ON corporate_event(successor,event_on)",
    "CREATE INDEX IF NOT EXISTS registry_record_entity ON registry_record(entity_key)",
    "CREATE INDEX IF NOT EXISTS ownership_owner ON ownership(owner,observed_on)",
    "CREATE INDEX IF NOT EXISTS ownership_subject ON ownership(subject,observed_on)",
]
TABLES = {
    "meta": (("key", "value"), ("key",)),
    "registry_record": (
        ("state", "source_key", "record_key", "entity_key", "payload"),
        ("state", "source_key", "record_key"),
    ),
    "receipt": (
        ("state", "source_key", "endpoint", "sha256", "payload"),
        ("state", "source_key", "endpoint", "sha256"),
    ),
    "checkpoint": (("state", "source_key", "payload"), ("state", "source_key")),
    "corporate_event": (
        ("event_id", "predecessor", "successor", "event_on", "payload"),
        ("event_id",),
    ),
    "ownership": (
        ("assertion_id", "owner", "subject", "observed_on", "payload"),
        ("assertion_id",),
    ),
}


def as_json(value):
    return json.dumps(
        codec.unstructure(value),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


class Store:
    def __init__(self, connection, placeholder="?"):
        self.connection = connection
        self.placeholder = placeholder
        with self.transaction():
            for statement in DDL:
                self.execute(statement)
            got = self.execute("SELECT value FROM meta WHERE key=?", ("schema_version",)).fetchone()
            if got and got[0] != str(SCHEMA_VERSION):
                raise ValueError(f"Incompatible registry database schema {got[0]}.")
            self.upsert("meta", [("schema_version", str(SCHEMA_VERSION))])

    @classmethod
    def sqlite(cls, path):
        connection = sqlite3.connect(path)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA busy_timeout=30000")
        return cls(connection)

    @classmethod
    def postgres(cls, dsn):
        import psycopg

        return cls(psycopg.connect(dsn, autocommit=True), "%s")

    def transaction(self):
        return self.connection if self.placeholder == "?" else self.connection.transaction()

    def execute(self, statement, params=()):
        return self.connection.execute(statement.replace("?", self.placeholder), params)

    def upsert(self, table, rows, *, append_only=False):
        columns, keys = TABLES[table]
        binds = ",".join([self.placeholder] * len(columns))
        update = ",".join(f"{col}=excluded.{col}" for col in columns if col not in keys)
        tail = "NOTHING" if append_only else f"UPDATE SET {update}"
        with self.cursor() as cur:
            cur.executemany(
                f"INSERT INTO {table}({','.join(columns)}) VALUES({binds}) ON CONFLICT({','.join(keys)}) DO {tail}",
                rows,
            )

    def cursor(self):
        from contextlib import closing

        return closing(self.connection.cursor())

    def get_checkpoint(self, state, source):
        item = self.execute(
            "SELECT payload FROM checkpoint WHERE state=? AND source_key=?",
            (state, source),
        ).fetchone()
        return json.loads(item[0]) if item else None

    def record_page(self, state, source, records: list[Record], receipt: PageReceipt, position):
        with self.transaction():
            self.upsert(
                "registry_record",
                [(r.state, r.source_key, r.record_key, r.entity_key, as_json(r)) for r in records],
            )
            self.upsert(
                "receipt",
                [(state, source, receipt.endpoint, receipt.sha256, as_json(receipt))],
                append_only=True,
            )
            self.upsert("checkpoint", [(state, source, json.dumps(position, sort_keys=True))])

    def add_relationship(self, relation: Relationship):
        if relation.owner_entity_key == relation.subject_entity_key or not relation.locator or not relation.citation.startswith("https://"):
            raise ValueError("Relationship requires distinct companies and a cited evidence locator.")
        if relation.percentage is not None and not 0 <= relation.percentage <= 100:
            raise ValueError("Ownership percentage out of range.")
        if relation.effective_start and relation.effective_end and relation.effective_start > relation.effective_end:
            raise ValueError("Invalid effective interval.")
        with self.transaction():
            self.upsert(
                "ownership",
                [
                    (
                        relation.assertion_id,
                        relation.owner_entity_key,
                        relation.subject_entity_key,
                        relation.observed_on.isoformat(),
                        as_json(relation),
                    )
                ],
                append_only=True,
            )

    def add_event(self, event: CorporateEvent):
        if event.predecessor == event.successor or not event.citation.startswith("https://"):
            raise ValueError("Corporate event requires distinct parties and a source.")
        with self.transaction():
            self.upsert(
                "corporate_event",
                [
                    (
                        event.event_id,
                        event.predecessor,
                        event.successor,
                        event.event_on.isoformat(),
                        as_json(event),
                    )
                ],
                append_only=True,
            )

    def records_for(self, entity_key):
        cursor = self.execute(
            "SELECT payload FROM registry_record WHERE entity_key=? ORDER BY source_key,record_key",
            (entity_key,),
        )
        return tuple(codec.structure(json.loads(payload), Record) for (payload,) in cursor)

    def claims_for(self, entity_key, observed_on=None):
        query = "SELECT payload FROM ownership WHERE (owner=? OR subject=?)"
        params = (entity_key, entity_key)
        if observed_on is not None:
            query += " AND observed_on=?"
            params += (observed_on.isoformat(),)
        cursor = self.execute(query + " ORDER BY observed_on,assertion_id", params)
        return tuple(codec.structure(json.loads(payload), Relationship) for (payload,) in cursor)

    def events_for(self, entity_key):
        cursor = self.execute(
            "SELECT payload FROM corporate_event WHERE predecessor=? OR successor=? ORDER BY event_on,event_id",
            (entity_key, entity_key),
        )
        return tuple(codec.structure(json.loads(payload), CorporateEvent) for (payload,) in cursor)

    def counts(self):
        return {table: self.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in TABLES if table != "meta"}

    def migrate_to(self, destination, size=2000):
        if size < 1:
            raise ValueError("Migration batch size must be positive.")
        # Single target transaction ensures queries never observe a half-transferred ledger.
        # Callers must pause source writers for an exact snapshot.
        counts = {}
        with destination.transaction():
            for table, (columns, keys) in TABLES.items():
                order = ",".join(keys)
                counts[table] = 0
                # Portable keyset pagination keeps memory bounded on both databases.
                last = None
                while True:
                    where = "" if last is None else f" WHERE ({order}) > ({','.join(['?'] * len(keys))})"
                    rows = self.execute(
                        f"SELECT {','.join(columns)} FROM {table}{where} ORDER BY {order} LIMIT ?",
                        (*(last or ()), size),
                    ).fetchall()
                    if not rows:
                        break
                    destination.upsert(
                        table,
                        rows,
                        append_only=table in {"receipt", "ownership", "corporate_event"},
                    )
                    counts[table] += len(rows)
                    last = tuple(rows[-1][columns.index(key)] for key in keys)
        return counts
