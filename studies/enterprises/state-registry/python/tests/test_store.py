import os
import sqlite3
import tempfile
import unittest
from datetime import UTC, date, datetime
from pathlib import Path

from gvmt_registry import STATES, Record, codec, get_adapter
from gvmt_registry.ingest import ingest_csv
from gvmt_registry.models import Kind, PageReceipt, Relationship
from gvmt_registry.store import TABLES, Store
from gvmt_registry.transport import page_url


def fixture(store):
    row = Record(
        state="NY",
        source_key="active",
        kind=Kind.REGISTRATION,
        registry_identifier="7",
        namespace="registry",
        record_key="7",
        legal_name="Café Co.",
        registry_filed_on=date(2020, 1, 1),
    )
    receipt = PageReceipt(
        endpoint="https://data.ny.gov/resource/test.json",
        fetched_at=datetime.now(UTC),
        sha256="a" * 64,
        source_rows=1,
        source_revision="version-A",
        continuation="7",
        status="page",
    )
    store.record_page("NY", "active", [row], receipt, {"cursor": "7"})
    store.add_relationship(
        Relationship(
            assertion_id="proof",
            owner_entity_key="CIK:1",
            subject_entity_key=row.entity_key,
            relationship="member",
            observed_on=date(2025, 1, 2),
            citation="https://www.sec.gov/",
            locator="Schedule A",
            percentage=50,
        )
    )
    return row


def compare(left, right):
    for table, (_columns, keys) in TABLES.items():
        sql = f"SELECT * FROM {table} ORDER BY {','.join(keys)}"
        if left.execute(sql).fetchall() != right.execute(sql).fetchall():
            raise AssertionError(f"Payload mismatch after migration: {table}")


class RegistryTests(unittest.TestCase):
    def test_50_importable_state_adapters(self):
        self.assertEqual(len(STATES), 50)
        self.assertEqual({get_adapter(code).profile.code for code in STATES}, set(STATES))

    def test_typed_roundtrip_and_authorized_projection(self):
        adapter = get_adapter("NY")
        source = adapter.source("active")
        normalized = adapter.project(
            source,
            {
                "dos_id": "1",
                "initial_dos_filing_date": "2020-01-01T00:00",
                "registered_agent": "Private",
                "current_entity_name": "Example Co.",
            },
        )
        data = codec.unstructure(normalized)
        self.assertEqual(data["registry_filed_on"], "2020-01-01")
        self.assertNotIn("registered_agent", data)
        self.assertEqual(codec.structure(data, Record), normalized)
        with self.assertRaises(ValueError):
            page_url(source, 100, "12' OR 1=1")

    def test_ct_source_preserves_distinct_publisher_rows_for_one_legal_id(self):
        adapter = get_adapter("CT")
        source = adapter.source("entities")
        self.assertEqual(source.order, "id")
        self.assertFalse(source.numeric_key)
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "ct.csv"
            path.write_text(
                "id,accountnumber,name,business_type,status,date_registration,state_or_territory_formation\n"
                "001A,7,Company A,Corp,Active,2020-01-01,CT\n"
                "001B,7,Company A,Corp,Active,2020-01-01,CT\n"
            )
            store = Store.sqlite(":memory:")
            self.addCleanup(store.connection.close)
            result = ingest_csv(store, adapter, source, path, batch=1)
            self.assertEqual(result["accepted"], 2)
            self.assertEqual(store.counts()["registry_record"], 2)
            first, second = (adapter.project(source, {"id": locator, "accountnumber": "7"}) for locator in ("001A", "001B"))
            self.assertEqual(first.entity_key, second.entity_key)
            self.assertNotEqual(first.record_key, second.record_key)
            self.assertEqual(first.source_record_identifier, "001A")
            with self.assertRaisesRegex(ValueError, "source row identifier"):
                adapter.project(source, {"accountnumber": "7"})

    def test_csv_source_receipts_and_revision_guard(self):
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / "business.csv"
            path.write_text(
                "dos_id,current_entity_name,entity_type,jurisdiction,initial_dos_filing_date\n"
                "1,Company A,Corp,New York,2020-01-01\n"
                "2,Company B,Corp,New York,2020-01-02\n"
            )
            s = Store.sqlite(":memory:")
            a = get_adapter("NY")
            source = a.source("active")
            result = ingest_csv(s, a, source, path, batch=1)
            self.assertTrue(result["done"])
            self.assertEqual(s.counts()["registry_record"], 2)
            self.assertEqual(ingest_csv(s, a, source, path), result)
            path.write_text(path.read_text() + "3,Company C,Corp,New York,2020-01-03\n")
            with self.assertRaises(ValueError):
                ingest_csv(s, a, source, path)

    def test_sqlite_copy_and_deduplication(self):
        a, b = Store(sqlite3.connect(":memory:")), Store(sqlite3.connect(":memory:"))
        fixture(a)
        a.migrate_to(b, size=1)
        a.migrate_to(b, size=1)
        compare(a, b)
        self.assertEqual(b.counts()["ownership"], 1)

    @unittest.skipUnless(
        os.environ.get("GVMT_TEST_POSTGRES_DSN"),
        "requires PostgreSQL integration database",
    )
    def test_sqlite_postgres_sqlite_exact_roundtrip(self):
        a, b = Store.sqlite(":memory:"), Store.sqlite(":memory:")
        postgres = Store.postgres(os.environ["GVMT_TEST_POSTGRES_DSN"])
        self.addCleanup(postgres.connection.close)
        self.assertTrue(all(count == 0 for count in postgres.counts().values()))
        fixture(a)
        a.migrate_to(postgres, size=1)
        compare(a, postgres)
        postgres.migrate_to(b, size=1)
        compare(a, b)
