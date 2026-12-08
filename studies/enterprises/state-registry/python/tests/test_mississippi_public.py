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
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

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

    def test_range_projection_rejects_rows_outside_both_inclusive_bounds(self):
        self.workbook([ROW])
        with self.assertRaisesRegex(ValueError, "outside the diagnostic date"):
            public.capture(self.target, existing=self.original, day=date(2024, 1, 1), end=date(2024, 1, 11))
        self.assertEqual(
            public.capture(self.target, existing=self.original, day=date(2024, 1, 12), end=date(2024, 1, 15))["formation_end_filter"],
            "2024-01-15",
        )

    def test_visible_report_count_enforces_one_workbook_ceiling(self):
        self.assertEqual(public.report_count("1 - 20 of 1,044,847 items"), 1_044_847)
        self.assertEqual(public.report_count("No items to display"), 0)
        self.assertEqual(public.report_count("1 - 20 of 287483 items"), 287_483)
        for total in (0, 300_001, 1_044_847):
            with self.subTest(total=total), self.assertRaisesRegex(ValueError, "no workbook"):
                public.require_exportable(total)
        self.assertIsNone(public.require_exportable(300_000))
        with self.assertRaises(ValueError):
            public.report_count("Service unavailable")

    def test_only_ordinary_get_retries_are_bounded_and_denials_are_terminal(self):
        def response(status, headers=None):
            return SimpleNamespace(ok=status == 200, status=status, headers=headers or {})

        page = MagicMock(url=public.REPORT)
        pause = MagicMock()
        page.goto.side_effect = [response(503), response(502), response(200)]
        public.load_report(page, TimeoutError, pause=pause)
        self.assertEqual(page.goto.call_count, 3)
        self.assertEqual([call.args[0] for call in pause.call_args_list], [2, 4])

        for status, headers in [(403, {}), (429, {}), (503, {"retry-after": "60"})]:
            with self.subTest(status=status):
                page.reset_mock()
                page.goto.side_effect = [response(status, headers), response(200)]
                with self.assertRaises(public.PublisherStop) as result:
                    public.load_report(page, TimeoutError, pause=pause)
                self.assertEqual(result.exception.stage, "page")
                self.assertEqual(page.goto.call_count, 1)

    def test_reservation_survives_uncertain_delivery_and_preserves_previous_rows(self):
        gate = self.root / "gate.json"
        existing = self.root / "validated"
        existing.mkdir()
        (existing / "evidence.json").write_text('{"normalized_rows":80}')

        def interrupted(_output, *, before_export, **_options):
            before_export()
            raise ValueError("connection lost after click")

        with patch.object(public, "capture", side_effect=interrupted) as capture:
            with self.assertRaisesRegex(ValueError, "connection lost"):
                public.public_pass(self.target, gate)
            with self.assertRaises(public.GateActive):
                public.public_pass(self.target, gate)
        capture.assert_called_once()
        self.assertFalse(self.target.exists())
        self.assertEqual((existing / "evidence.json").read_text(), '{"normalized_rows":80}')
        self.assertEqual(json.loads(gate.read_text())["reason"], "workbook submission reserved")

    def test_failed_export_replaces_reservation_with_provider_retry_after(self):
        gate = self.root / "gate.json"
        failure = public.PublisherStop(503, "3600", now=datetime.now(UTC))

        def rejected(_output, *, before_export, **_options):
            before_export()
            raise failure

        with patch.object(public, "capture", side_effect=rejected):
            with self.assertRaises(public.PublisherStop):
                public.public_pass(self.target, gate)
        self.assertEqual(public.pending_stop(gate), failure.evidence())
        self.assertFalse(self.target.exists())

    def test_check_only_never_enters_workbook_capture(self):
        gate = self.root / "gate.json"
        with patch.object(public, "capture") as capture, patch.object(public, "download", return_value=([], 268_418)) as read:
            result = public.public_pass(self.target, gate, check_only=True)
        capture.assert_not_called()
        self.assertTrue(read.call_args.kwargs["check_only"])
        self.assertEqual(result["publisher_filtered_count"], 268_418)
        self.assertFalse(result["workbook_requested"])
        self.assertFalse(gate.exists())
        self.assertFalse(self.target.exists())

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

    def test_retained_export_survives_validation_and_reprocesses_without_network(self):
        self.workbook([ROW])
        original = self.original.read_bytes()
        checkpoint, gate = self.root / "capture.download", self.root / "stop.json"

        def fake_download(workbook, _timeout, _executable, _proxy, **options):
            options["before_export"]()
            workbook.write_bytes(original)
            return [200], 1

        with (
            patch.object(public, "download", side_effect=fake_download),
            patch.object(public, "project", side_effect=ValueError("local parse failed")),
            self.assertRaisesRegex(ValueError, "local parse failed"),
        ):
            public.public_pass(self.target, gate, checkpoint=checkpoint)
        self.assertFalse(self.target.exists())
        self.assertEqual((checkpoint / "source.xls").read_bytes(), original)
        self.assertEqual(checkpoint.stat().st_mode & 0o777, 0o700)
        self.assertEqual((checkpoint / "source.xls").stat().st_mode & 0o777, 0o600)
        self.assertIsNotNone(public.pending_stop(gate))
        with patch.object(public, "download", side_effect=AssertionError("no second HTTP request")):
            receipt = public.public_pass(self.target, gate, checkpoint=checkpoint)
        self.assertEqual(receipt["publisher_filtered_count"], 1)
        self.assertEqual(receipt["export_http_statuses"], [200])

    def test_retained_checkpoint_rejects_filter_or_hash_changes(self):
        self.workbook([ROW])
        checkpoint, gate = self.root / "checkpoint", self.root / "stop.json"
        public.retain_download(checkpoint, self.original, [200], 1, None, None)
        with patch.object(public, "download", side_effect=AssertionError("no HTTP request")):
            with self.assertRaisesRegex(ValueError, "formation filter differs"):
                public.public_pass(self.target, gate, checkpoint=checkpoint, day=date(2024, 1, 12))
            (checkpoint / "source.xls").write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "size or checksum"):
                public.public_pass(self.target, gate, checkpoint=checkpoint)

    def test_exact_repeated_header_and_non_record_formatting_do_not_add_rows(self):
        self.workbook([(None,) * 6 + ("Formatting only", None), HEADER, ROW])
        receipt = public.capture(self.target, existing=self.original)
        self.assertEqual(receipt["normalized_rows"], 1)

    def test_missing_business_row_keeps_only_non_sensitive_diagnostic(self):
        self.workbook([(None, "Do not leak this name", *ROW[2:])])
        with self.assertRaisesRegex(ValueError, "worksheet row 2: blank ID") as error:
            public.capture(self.target, existing=self.original)
        self.assertNotIn("Do not leak", str(error.exception))
        self.assertFalse(self.target.exists())
