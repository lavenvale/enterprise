"""Fixture for the projected Virginia registry and filing index."""
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

from gvmt_registry import get_adapter
from gvmt_registry.ingest import ingest_shards
from gvmt_registry.store import Store

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from virginia_scc import prepare


class VirginiaSCCTest(unittest.TestCase):
    def test_canonical_shards_keep_entity_and_filing_evidence_distinct(self):
        adapter = get_adapter("VA")
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = Store.sqlite(root / "canonical.sqlite")
            fixtures = {
                "corporation": {"_id": 21, "EntityID": " 001 ", "Name": "Example Corp.", "Status": "ACTIVE ",
                                "Status Date": "5/2/2020", "IncorpDate": "4/3/1980", "IncorpState": "VA",
                                "RA-Name": "Do not retain", "Street1": "Do not retain"},
                "amendment": {"_id": 22, "EntityID": "001", "AmenDate": "5/2/2020", "AmenType1": "Name Change",
                              "AmenType2": "Authorized Shares", "AmenType3": "Name Change", "Stock1": "omit"},
            }
            for name, row in fixtures.items():
                source = adapter.source("scc-" + name)
                endpoint, resource_id = source.url.split("?resource_id=")
                capture = root / f"{name}.sqlite"
                with sqlite3.connect(capture) as db:
                    db.executescript("CREATE TABLE records(source_row INTEGER PRIMARY KEY,payload TEXT);"
                                     "CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);")
                    db.execute("INSERT INTO records VALUES (?,?)", (row["_id"], json.dumps(row)))
                    db.executemany("INSERT INTO metadata VALUES (?,?)", (
                        ("provenance", json.dumps(dict(dataset=name, endpoint=endpoint, resource_id=resource_id,
                                                       publisher_revision="fixture-revision"))),
                        ("checkpoint", json.dumps(dict(count=1, total=1, complete=True))),
                    ))
                manifest = prepare(capture, root / name, name)
                outcome = ingest_shards(store, adapter, source, manifest)
                self.assertTrue(outcome["done"])
                self.assertEqual(outcome["accepted"], 1)
                self.assertEqual(outcome, ingest_shards(store, adapter, source, manifest))
            rows = dict(store.execute("SELECT source_key,payload FROM registry_record").fetchall())
            company = json.loads(rows["scc-corporation"])
            amend = json.loads(rows["scc-amendment"])
            self.assertEqual(company["kind"], "registration")
            self.assertEqual(company["registry_identifier"], amend["registry_identifier"])
            self.assertEqual(company["entity_type"], "Corporation")
            self.assertEqual(company["registry_filed_on"], "1980-04-03")
            self.assertNotIn("Do not retain", rows["scc-corporation"])
            self.assertEqual(amend["kind"], "filing_index_event")
            self.assertEqual(amend["filing_type"], "Name Change; Authorized Shares")
            self.assertEqual(amend["effective_on"], "2020-05-02")
            self.assertNotIn("filing_identifier", amend)
            self.assertEqual(amend["source_record_identifier"], "22")
            store.connection.close()
