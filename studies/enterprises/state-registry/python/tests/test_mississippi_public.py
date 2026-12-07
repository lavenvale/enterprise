"""Check the bounded public workbook route fails closed and keeps scoped evidence."""

import importlib.util
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from importlib import import_module
from pathlib import Path
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    public = import_module("mississippi_public")

HEADER = (
    "Business Id",
    "Business Name",
    "Profile Type",
    "Domicile Type",
    "Status",
    "Formation Date",
    "Address Line1",
    "Registered Agent",
)
ROW = (101, "Example LLC", "Limited Liability Company", "Foreign", "Inactive", datetime(2024, 1, 12), "Omit address", "Omit person")


class MississippiPublicTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.original = self.root / "workbook.raw"
        self.target = self.root / "out"

    def workbook(self, rows, header=HEADER):
        if importlib.util.find_spec("openpyxl") is None:
            self.skipTest("requires the public-report optional dependency")
        from openpyxl import Workbook

        workbook = Workbook()
        workbook.active.append(header)
        for row in rows:
            workbook.active.append(row)
        workbook.save(self.original)

    def test_automatic_workbook_is_imported_and_contacts_are_dropped(self):
        self.workbook([ROW])
        contents = self.original.read_bytes()

        def fake_download(workbook, _timeout, _executable, _proxy, day=None):
            workbook.write_bytes(contents)
            return [200], 1 if day else None

        with patch.object(public, "download", side_effect=fake_download) as method:
            receipt = public.capture(self.target)
        method.assert_called_once()
        self.assertEqual(receipt["normalized_rows"], 1)
        self.assertEqual(receipt["acquisition"], "official-public-export")
        self.assertFalse(receipt["full_registry"])
        self.assertFalse(receipt["cap_reached"])
        self.assertEqual(sorted(p.name for p in self.target.iterdir()), ["evidence.json", "registry.sqlite"])
        with closing(sqlite3.connect(self.target / "registry.sqlite")) as ledger:
            raw = ledger.execute("SELECT payload FROM registry_record").fetchone()[0]
        row = json.loads(raw)
        self.assertEqual(row["registry_reported_formation_on"], "2024-01-12")
        self.assertEqual(row["domicile"], "Foreign")
        self.assertNotIn("Omit", raw)
        self.assertNotIn("registry_filed_on", row)

    def test_formation_date_reconciles_the_entire_workbook(self):
        self.workbook([ROW])
        correct = date(2024, 1, 12)
        with self.assertRaisesRegex(ValueError, "outside the diagnostic date"):
            public.capture(self.target, existing=self.original, day=date(2024, 1, 13))
        self.assertFalse(self.target.exists())
        original = self.original.read_bytes()

        def incomplete(workbook, _timeout, _executable, _proxy, day=None):
            self.assertEqual(day, correct)
            workbook.write_bytes(original)
            return [200], 2

        with patch.object(public, "download", side_effect=incomplete):
            with self.assertRaisesRegex(ValueError, "does not reconcile"):
                public.capture(self.target, day=correct)
        self.assertFalse(self.target.exists())
        self.assertEqual(public.capture(self.target, existing=self.original, day=correct)["formation_date_filter"], "2024-01-12")

    def test_duplicate_ids_do_not_produce_a_snapshot(self):
        self.workbook([ROW, ROW])
        with self.assertRaisesRegex(ValueError, "did not reconcile"):
            public.capture(self.target, existing=self.original)
        self.assertFalse(self.target.exists())

    def test_limit_stays_partial_or_rejects_excess(self):
        self.workbook([ROW, (102, *ROW[1:])])
        with patch.object(public, "PUBLIC_REPORT_LIMIT", 1), self.assertRaisesRegex(ValueError, "export cap"):
            public.capture(self.target, existing=self.original)
        self.assertFalse(self.target.exists())
        with patch.object(public, "PUBLIC_REPORT_LIMIT", 2):
            receipt = public.capture(self.target, existing=self.original)
        self.assertTrue(receipt["cap_reached"])
        self.assertFalse(receipt["full_registry"])

    def test_report_text_dates_preserve_the_source_calendar_day(self):
        self.assertEqual(public.parse_report_date("12/03/2026 12:00:00 AM"), "2026-12-03")
        self.assertEqual(public.parse_report_date("12/03/2026"), "2026-12-03")
        with self.assertRaises(ValueError):
            public.parse_report_date("12/32/2026 12:00:00 AM")

    def test_site_controls_backoff_and_hard_denials(self):
        now = datetime(2026, 12, 7, 22, 0, tzinfo=UTC)
        throttle = public.PublisherStop(429, "3600", now=now).evidence()
        self.assertEqual(throttle["status"], "retry")
        self.assertEqual(throttle["retry_not_before_utc"], "2026-12-07T23:00:00+00:00")
        hours = public.PublisherStop(503, "Tue, 08 Dec 2026 01:00:00 GMT", now=now).evidence()
        self.assertEqual(hours["retry_not_before_utc"], "2026-12-08T01:00:00+00:00")
        self.assertEqual(public.PublisherStop(503, None, now=now).not_before, "2026-12-08T22:00:00+00:00")
        self.assertEqual(public.PublisherStop(403, "10", now=now).evidence()["status"], "stopped")
        self.assertIsNone(public.PublisherStop(403, "10", now=now).not_before)

    def test_persisted_stop_honors_retry_after_across_processes(self):
        gate = self.root / "stop.json"
        now = datetime(2026, 12, 7, 22, 0, tzinfo=UTC)
        decision = public.PublisherStop(429, "3600", now=now).evidence()
        gate.write_text(json.dumps(decision))
        self.assertEqual(public.pending_stop(gate, now=now), decision)
        self.assertIsNone(public.pending_stop(gate, now=now + timedelta(hours=1)))
        denial = public.PublisherStop(403, now=now).evidence()
        gate.write_text(json.dumps(denial))
        self.assertEqual(public.pending_stop(gate, now=now + timedelta(days=10)), denial)

    def test_generated_rate_limit_is_not_published_as_empty_workbook(self):
        with patch.object(public, "download", side_effect=public.PublisherStop(429, "120")), self.assertRaises(public.PublisherStop):
            public.capture(self.target)
        self.assertFalse(self.target.exists())

    def test_html_error_is_not_a_workbook(self):
        self.original.write_text("<html><p>Service Unavailable</p></html>")
        with self.assertRaisesRegex(ValueError, "not an HTML/error response"):
            public.capture(self.target, existing=self.original)
        self.assertFalse(self.target.exists())

    def test_formula_in_identity_projection_is_rejected(self):
        self.workbook([(101, "=1+1", *ROW[2:])])
        with self.assertRaisesRegex(ValueError, "Formula"):
            public.capture(self.target, existing=self.original)
        self.assertFalse(self.target.exists())
