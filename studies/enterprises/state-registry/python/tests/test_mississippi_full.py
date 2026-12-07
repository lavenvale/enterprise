"""Check full Mississippi intake rejects a false or inconsistent completion."""

import importlib.util
import json
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("mississippi_full", Path(__file__).resolve().parents[1] / "tools" / "mississippi_full.py")
capture_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(capture_module)

SOURCE = "https://corp.sos.ms.gov/corpreporting/Corp/BusinessSearch3"
HEADER = "Business Id,Business Name,Profile Type,Domicile Type,Status,Formation Date,Address Line1,Agent Name\n"
ROWS = "101,Test A,LLC,Domestic,Active,12/03/2026,1 Omit Lane,Omit One\n102,Test B,LLC,Foreign,Inactive,2024-01-12,2 Omit Lane,Omit Two\n"


class MississippiFullTests(unittest.TestCase):
    def run_capture(self, path, destination, expected):
        capture_module.capture(path, destination, expected, SOURCE, date(2026, 12, 7), "all status classes")

    def test_real_public_ceiling_cannot_be_called_full(self):
        with self.assertRaisesRegex(ValueError, "capped public report"):
            self.run_capture(Path("unread.csv"), Path("not_created"), 300_000)

    def test_reconciled_file_retains_status_domicile_and_date_but_not_contacts(self):
        with tempfile.TemporaryDirectory() as workspace, patch.object(capture_module, "PUBLIC_REPORT_LIMIT", 1):
            root = Path(workspace)
            source, target = root / "input.csv", root / "out"
            source.write_text(HEADER + ROWS)
            self.run_capture(source, target, 2)
            receipt = json.loads((target / "evidence.json").read_text())
            self.assertEqual(receipt["normalized_rows"], 2)
            with sqlite3.connect(target / "registry.sqlite") as ledger:
                items = [json.loads(row[0]) for row in ledger.execute("SELECT payload FROM registry_record ORDER BY record_key")]
            self.assertEqual(items[1]["domicile"], "Foreign")
            self.assertEqual(items[1]["registry_reported_formation_on"], "2024-01-12")
            self.assertNotIn("registry_filed_on", items[1])
            self.assertNotIn("Omit", json.dumps(items))

    def test_short_file_and_duplicate_ids_fail_without_publishing_a_snapshot(self):
        with tempfile.TemporaryDirectory() as workspace, patch.object(capture_module, "PUBLIC_REPORT_LIMIT", 1):
            root = Path(workspace)
            source, target = root / "input.csv", root / "out"
            source.write_text(HEADER + ROWS)
            with self.assertRaisesRegex(ValueError, "disagrees"):
                self.run_capture(source, target, 3)
            self.assertFalse(target.exists())
            source.write_text(HEADER + ROWS.replace("102,", "101,"))
            with self.assertRaisesRegex(ValueError, "verification failed"):
                self.run_capture(source, target, 2)
            self.assertFalse(target.exists())

    def test_verified_projection_survives_an_interruption_and_is_reused(self):
        with tempfile.TemporaryDirectory() as workspace, patch.object(capture_module, "PUBLIC_REPORT_LIMIT", 1):
            root = Path(workspace)
            source, target, staging = root / "input.csv", root / "out", root / "work"
            source.write_text(HEADER + ROWS)
            args = (source, target, 2, SOURCE, date(2026, 12, 7), "all status classes", staging)
            with patch.object(capture_module, "ingest_csv", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                capture_module.capture(*args)
            self.assertTrue((staging / "projection.json").is_file())
            self.assertFalse(target.exists())
            source.write_text(HEADER + ROWS.replace("Test B", "Changed"))
            with self.assertRaisesRegex(ValueError, "different Mississippi capture"):
                capture_module.capture(*args)
            source.write_text(HEADER + ROWS)
            with patch.object(capture_module, "project", side_effect=AssertionError("Unexpected reprojection")):
                capture_module.capture(*args)
            result = json.loads((target / "evidence.json").read_text())
            self.assertEqual(result["normalized_rows"], 2)
            self.assertEqual(result["sqlite_sha256"], capture_module.file_sha256(target / "registry.sqlite"))
