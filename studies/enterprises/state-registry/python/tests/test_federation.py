import contextlib
import hashlib
import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from gvmt_registry.federation import Entity, Federation, FederationError, Filters
from gvmt_registry.federation_cli import main

CATALOG = """
PRAGMA user_version=1;
CREATE TABLE scope(state TEXT,source TEXT,revision TEXT,kind TEXT,row_count INTEGER,
  shard_count INTEGER,exhausted INTEGER,PRIMARY KEY(state,source,revision,kind));
CREATE TABLE shard(schema_version INTEGER NOT NULL,state TEXT NOT NULL,source TEXT NOT NULL,
  revision TEXT NOT NULL,kind TEXT NOT NULL,ordinal INTEGER NOT NULL,path TEXT NOT NULL UNIQUE,
  sha256 TEXT NOT NULL,row_count INTEGER NOT NULL,first_key TEXT NOT NULL,last_key TEXT NOT NULL,
  exhausted INTEGER NOT NULL,PRIMARY KEY(state,source,revision,kind,ordinal));
"""
REGISTRATION = """
PRAGMA user_version=1;
CREATE TABLE registration(source_key TEXT PRIMARY KEY,registry_identifier TEXT NOT NULL,
   legal_name TEXT,entity_type TEXT,status TEXT,reported_formation_on TEXT);
CREATE INDEX registration_identifier ON registration(registry_identifier);
"""
RELATIONSHIP = """
PRAGMA user_version=1;
CREATE TABLE relationship(source_key TEXT PRIMARY KEY,from_state TEXT NOT NULL,from_source TEXT NOT NULL,
   from_identifier TEXT NOT NULL,to_state TEXT NOT NULL,to_source TEXT NOT NULL,to_identifier TEXT NOT NULL,
   relation_type TEXT NOT NULL,evidence_ref TEXT NOT NULL,observed_on TEXT);
CREATE INDEX edge_from ON relationship(from_state,from_source,from_identifier);
CREATE INDEX edge_to ON relationship(to_state,to_source,to_identifier);
"""


class FederationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.catalog = self.root / "catalog.sqlite"
        with contextlib.closing(sqlite3.connect(self.catalog)) as db:
            db.executescript(CATALOG)

    def write_scope(self, state, source, chunks, *, revision="r1", kind="registration", exhausted=1):
        relationship = kind == "relationship"
        table = "relationship" if relationship else "registration"
        schema = RELATIONSHIP if relationship else REGISTRATION
        with contextlib.closing(sqlite3.connect(self.catalog)) as catalog:
            offset = 0
            for ordinal, chunk in enumerate(chunks):
                path = Path("shards") / state / source / f"{revision}-{kind}-{ordinal:04d}.sqlite"
                file = self.root / path
                file.parent.mkdir(parents=True, exist_ok=True)
                rows = []
                for i, row in enumerate(chunk):
                    values = row if relationship else (*row, None, None, None)
                    rows.append((f"{offset+i:020d}", *values))
                with contextlib.closing(sqlite3.connect(file)) as shard:
                    shard.executescript(schema)
                    shard.executemany(f"INSERT INTO {table} VALUES({','.join('?' for _ in rows[0])})", rows)
                    shard.commit()
                sha = hashlib.sha256(file.read_bytes()).hexdigest()
                catalog.execute("INSERT INTO shard VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                                (1, state, source, revision, kind, ordinal, path.as_posix(), sha, len(rows),
                                 rows[0][0], rows[-1][0], exhausted))
                offset += len(rows)
            catalog.execute("INSERT INTO scope VALUES(?,?,?,?,?,?,?)",
                            (state, source, revision, kind, offset, len(chunks), exhausted))
            catalog.commit()

    def change(self, command, args=()):
        with contextlib.closing(sqlite3.connect(self.catalog)) as db:
            db.execute(command, args)
            db.commit()

    def digest(self):
        return hashlib.sha256(self.catalog.read_bytes()).hexdigest()

    def test_multistate_pagination_and_publisher_collision(self):
        self.write_scope("PA", "business", [[("42", "Same"), ("51", "Second")]])
        self.write_scope("OH", "business", [[("42", "Same")], [("43", "Other")]], exhausted=0)
        self.write_scope("OH", "filings", [[("42", "Same")]], kind="filing_index_event")
        before = self.digest()
        reader = Federation(self.catalog)
        first = reader.page(limit=1)
        self.assertEqual(first.records[0]["provenance"]["state"], "OH")
        self.assertEqual(first.coverage, "indexed_partial")
        self.assertIsNotNone(first.next_cursor)
        next_page = Federation(self.catalog).page(limit=2, cursor=first.next_cursor)
        last = reader.page(limit=2, cursor=next_page.next_cursor)
        together = first.records + next_page.records + last.records
        self.assertEqual([r["registry_identifier"] for r in together], ["42", "43", "42", "51"])
        self.assertEqual(reader.page(Filters(identifier="42")).records, (together[0], together[2]))
        self.assertEqual(reader.page(Filters(name_prefix="Sa")).records, (together[0], together[2]))
        self.assertEqual(reader.page(Filters(name_prefix="%")).records, ())
        self.assertEqual(len(reader.page(Filters(kind="filing_index_event")).records), 1)
        self.assertIsNone(last.next_cursor)
        self.assertEqual(before, self.digest())
        self.assertFalse(list(self.root.rglob("*-wal")))
        self.assertFalse(list(self.root.rglob("*-journal")))

    def test_scope_ambiguity_zero_coverage_and_stale_cursor(self):
        self.write_scope("OH", "register", [[("01", "First"), ("02", "Second")]])
        self.write_scope("PA", "register", [])
        reader = Federation(self.catalog)
        self.assertEqual(reader.page(Filters(state="PA")).coverage, "indexed_complete")
        self.assertEqual(reader.page(Filters(state="PA")).records, ())
        self.assertEqual(reader.page(Filters(state="MS")).coverage, "unindexed")
        first = reader.page(Filters(state="OH"), limit=1)
        with self.assertRaisesRegex(FederationError, "different query"):
            reader.page(Filters(state="PA"), cursor=first.next_cursor)
        with self.assertRaisesRegex(FederationError, "invalid cursor"):
            reader.page(cursor="%")
        for cursor in ("W10", "e30", "bnVsbA"):
            with self.assertRaises(FederationError):
                reader.page(cursor=cursor)
        self.change("UPDATE scope SET exhausted=0 WHERE state='OH'")
        self.change("UPDATE shard SET exhausted=0 WHERE state='OH'")
        with self.assertRaisesRegex(FederationError, "different query"):
            reader.page(Filters(state="OH"), cursor=first.next_cursor)
        self.write_scope("OH", "register", [[("10", "New")]], revision="r2")
        with self.assertRaisesRegex(FederationError, "multiple revisions"):
            reader.page(Filters(state="OH"))
        self.assertEqual(reader.page(Filters(state="OH", revision="r2")).records[0]["registry_identifier"], "10")

    def test_only_needed_chunks_open_and_missing_access_fails(self):
        self.write_scope("OH", "register", [[(f"{i:02d}-{j}", "Synthetic") for j in range(3)] for i in range(12)])
        missing = sorted((self.root / "shards/OH/register").glob("*.sqlite"))[-1]
        missing.unlink()
        reader = Federation(self.catalog)
        early = reader.page(Filters(state="OH"), limit=1)
        self.assertIsNotNone(early.next_cursor)
        self.assertEqual(len(reader._validated), 1)
        with self.assertRaisesRegex(FederationError, "missing or inaccessible"):
            reader.page(Filters(state="OH", identifier="unknown"))
        self.assertEqual(len(reader._validated), 11)

    def test_path_traversal_symlink_and_checksum(self):
        self.write_scope("OH", "register", [[("01", "First")]])
        shard = next(self.root.rglob("r1-*.sqlite"))
        original = shard.relative_to(self.root).as_posix()
        self.change("UPDATE shard SET path='../outside.sqlite'")
        with self.assertRaisesRegex(FederationError, "unsafe shard path"):
            Federation(self.catalog).page()
        self.change("UPDATE shard SET path=?", (original,))
        moved = self.root / "other.sqlite"
        shard.rename(moved)
        shard.symlink_to(moved)
        with self.assertRaisesRegex(FederationError, "not a regular file"):
            Federation(self.catalog).page()
        shard.unlink()
        moved.rename(shard)
        with shard.open("r+b") as stream:
            stream.write(b"corrupted")
        with self.assertRaisesRegex(FederationError, "checksum mismatch"):
            Federation(self.catalog).page()
        sha = hashlib.sha256(shard.read_bytes()).hexdigest()
        self.change("UPDATE shard SET sha256=?", (sha,))
        with self.assertRaisesRegex(FederationError, "cannot read SQLite snapshot"):
            Federation(self.catalog).page()

    def test_unsupported_schema_and_orphaned_metadata(self):
        self.write_scope("OH", "register", [[("01", "First")]])
        shard = next(self.root.rglob("r1-*.sqlite"))
        with contextlib.closing(sqlite3.connect(shard)) as db:
            db.execute("PRAGMA user_version=99")
        self.change("UPDATE shard SET sha256=?", (hashlib.sha256(shard.read_bytes()).hexdigest(),))
        with self.assertRaisesRegex(FederationError, "unsupported schema"):
            Federation(self.catalog).page()
        self.change("UPDATE scope SET shard_count=2")
        with self.assertRaisesRegex(FederationError, "totals disagree"):
            Federation(self.catalog).page()

    def test_invalid_schema_with_valid_checksum_and_live_sidecar(self):
        self.write_scope("OH", "register", [[("01", "First")]])
        shard = next(self.root.rglob("r1-*.sqlite"))
        journal = shard.with_name(shard.name + "-wal")
        journal.write_bytes(b"not a finalized snapshot")
        with self.assertRaisesRegex(FederationError, "active sidecar"):
            Federation(self.catalog).page()
        journal.unlink()
        with contextlib.closing(sqlite3.connect(shard)) as db:
            db.executescript("""
                ALTER TABLE registration RENAME TO good_registration;
                CREATE TABLE registration AS SELECT * FROM good_registration;
                DROP TABLE good_registration;
            """)
        self.change("UPDATE shard SET sha256=?", (hashlib.sha256(shard.read_bytes()).hexdigest(),))
        with self.assertRaisesRegex(FederationError, "invalid column contract"):
            Federation(self.catalog).page()

    def test_relationship_walk_preserves_source_direction_and_coverage(self):
        entity = Entity("OH", "example", "42")
        reader = Federation(self.catalog)
        self.assertEqual(reader.traverse(entity).coverage, "unindexed")
        self.write_scope("OH", "reviewed", [[("OH", "example", "42", "PA", "example", "42", "supersedes", "record 1", "2000-01-01")]],
                         kind="relationship")
        self.write_scope("PA", "reviewed", [[("PA", "example", "42", "NY", "another", "42", "successor", "record 2", None)]],
                         kind="relationship", exhausted=0)
        first = reader.traverse(entity)
        self.assertEqual(len(first.records), 1)
        self.assertEqual(first.records[0]["to_state"], "PA")
        self.assertEqual(first.coverage, "indexed_partial")
        deeper = reader.traverse(entity, max_hops=2)
        self.assertEqual([(r["to_state"], r["hop"]) for r in deeper.records], [("PA", 1), ("NY", 2)])
        self.assertTrue(reader.traverse(entity, max_hops=2, max_edges=1).truncated)
        self.assertFalse(reader.traverse(entity, max_hops=1, max_edges=1).truncated)
        reverse = reader.traverse(Entity("NY", "another", "42"))
        self.assertEqual(reverse.records[0]["from_state"], "PA")
        self.assertEqual(reverse.records[0]["evidence_ref"], "record 2")

    def test_cli_json_coverage_and_error(self):
        self.write_scope("OH", "register", [[("01", "First")]])
        out, err = io.StringIO(), io.StringIO()
        args = ["--catalog", str(self.catalog), "search"]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(main(args + ["--state", "OH", "--identifier", "01"]), 0)
            self.assertEqual(main(args + ["--state", "oh"]), 2)
        self.assertEqual(json.loads(out.getvalue())["coverage"], "indexed_complete")
        self.assertIn("uppercase", json.loads(err.getvalue())["error"])


if __name__ == "__main__":
    unittest.main()
