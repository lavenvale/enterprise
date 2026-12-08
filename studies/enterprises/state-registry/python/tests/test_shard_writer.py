import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path

from gvmt_registry.api import get_adapter
from gvmt_registry.ingest import signature
from gvmt_registry.models import Kind
from gvmt_registry.shards.writer import file_digest, pack
from gvmt_registry.store import Store


class ShardWriterTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.database = self.root / "private.sqlite"
        self.output = self.root / "pack"
        self.source = "active"

    def prepare(self, keys=("a", "b", "c"), *, state="IA", revision="2026-12-01", exhausted=False, bad=False):
        spec = get_adapter(state).source(self.source)
        store = Store.sqlite(self.database)
        with closing(store.connection), store.connection:
            clean = {
                "state": state,
                "source_key": self.source,
                "kind": Kind.REGISTRATION.value if not bad else Kind.FILING.value,
                "namespace": spec.namespace,
                "registry_identifier": "shared-id",
                "legal_name": "Two\nWords LLC",
                "entity_type": "LLC",
                "status": "Active",
                "registry_reported_formation_on": date(2020, 1, 2).isoformat(),
                "private_test_field": "SECRET_PRIVATE_SOURCE_SENTINEL",
                "invalid_dates": {"x": "SECRET_INVALID_DATE_SENTINEL"},
                "filing_identifier": "SECRET_FILING_ID_SENTINEL",
            }
            store.execute("DELETE FROM registry_record")
            store.upsert(
                "registry_record",
                [(state, self.source, key, "SECRET_PRIVATE_ENTITY_SENTINEL", json.dumps(clean)) for key in keys],
            )
            store.upsert(
                "checkpoint",
                [(state, self.source, json.dumps({
                    "mapping": signature(spec), "mode": "csv", "revision": revision, "accepted": len(keys), "done": exhausted
                }))],
            )

    def pack(self, output=None, **overrides):
        options = {"state": "IA", "source": self.source, "revision": "2026-12-01",
                   "rows_per_shard": 2, "public_approved": True} | overrides
        return pack(self.database, output or self.output, **options)

    @staticmethod
    def fetch(path, sql):
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as conn:
            return conn.execute(sql).fetchall()

    def test_pack_projects_only_approved_columns_and_preserves_duplicate_observations(self):
        self.prepare(exhausted=True)
        before = file_digest(self.database)
        result = self.pack()
        self.assertEqual((result["rows"], result["shards"], result["exhausted"]), (3, 2, True))
        catalog = self.output / "catalog.sqlite"
        self.assertEqual(self.fetch(catalog, "PRAGMA user_version"), [(1,)])
        self.assertEqual(self.fetch(catalog, "SELECT row_count,shard_count,exhausted FROM scope"), [(3, 2, 1)])
        batch = self.fetch(catalog, "SELECT ordinal,path,sha256,row_count,first_key,last_key FROM shard ORDER BY ordinal")
        rows = []
        for ordinal, path, checksum, count, first, last in batch:
            shard = self.output / path
            self.assertEqual(file_digest(shard), checksum)
            self.assertEqual(self.fetch(shard, "PRAGMA user_version"), [(1,)])
            self.assertEqual([v[1] for v in self.fetch(shard, "PRAGMA table_info(registration)")],
                             ["source_key", "registry_identifier", "legal_name", "entity_type", "status", "reported_formation_on"])
            data = self.fetch(shard, "SELECT * FROM registration ORDER BY source_key")
            self.assertEqual((len(data), data[0][0], data[-1][0]), (count, first, last))
            self.assertNotIn(b"SECRET_", shard.read_bytes())
            self.assertEqual(ordinal, len(rows) // 2)
            rows.extend(data)
        self.assertEqual([r[1:] for r in rows], [("shared-id", "Two Words LLC", "LLC", "Active", "2020-01-02")] * 3)
        self.assertEqual(file_digest(self.database), before)

    def test_deterministic_idempotent_and_immutable_revision(self):
        self.prepare()
        self.pack()
        first = self.fetch(self.output / "catalog.sqlite", "SELECT path,sha256,row_count FROM shard ORDER BY ordinal")
        peer = self.root / "other"
        self.pack(peer)
        self.assertEqual(first, self.fetch(peer / "catalog.sqlite", "SELECT path,sha256,row_count FROM shard ORDER BY ordinal"))
        self.pack()
        self.prepare(keys=("a",))
        with self.assertRaisesRegex(ValueError, "same publisher revision"):
            self.pack()
        self.assertEqual(first, self.fetch(self.output / "catalog.sqlite", "SELECT path,sha256,row_count FROM shard ORDER BY ordinal"))

    def test_zero_rows_explicit_scope_and_second_revision(self):
        self.prepare(keys=())
        self.pack()
        self.prepare(keys=("a",), revision="2026-12-02", exhausted=True)
        self.pack(revision="2026-12-02")
        cat = self.output / "catalog.sqlite"
        self.assertEqual(self.fetch(cat, "SELECT revision,row_count,shard_count,exhausted FROM scope ORDER BY revision"),
                         [("2026-12-01", 0, 0, 0), ("2026-12-02", 1, 1, 1)])

    def test_refuses_unapproved_mississippi_and_source_mismatch(self):
        self.prepare(bad=True)
        for options, message in [
            ({"public_approved": False}, "publication approval"),
            ({"state": "MS"}, "Mississippi"),
            ({"revision": "different"}, "checkpoint"),
            ({}, "publication scope"),
        ]:
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, message):
                self.pack(**options)
            self.assertFalse((self.output / "catalog.sqlite").exists())

    def test_refuses_private_ledger_inside_pack(self):
        self.prepare()
        with self.assertRaisesRegex(ValueError, "outside"):
            self.pack(self.root)


if __name__ == "__main__":
    unittest.main()
