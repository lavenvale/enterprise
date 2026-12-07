"""Interruption, overlap and authoritative replacement tests for the Mississippi registry."""

import csv
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from gvmt_registry import mississippi_aggregate as ms


class MississippiAggregateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.db = self.root / "ledger.sqlite"

    def create(self, name, kind, ids, observed="2026-12-07"):
        path = self.root / (name + ".csv")
        with path.open("w", newline="") as fd:
            out = csv.writer(fd)
            out.writerow(["business_id", "legal_name", "reported_formation_on", "domicile", "status"])
            out.writerows((x, f"{name} {x}", "2026-12-04", "Domestic", "Active") for x in ids)
        return ms.Capture(path, kind, observed, len(ids), ms.digest(path), "2026-12-04")

    def test_resume_after_interruption_and_idempotent_rerun(self):
        feed = self.create("report", "public-capped", ["1", "2", "3", "4", "5"])
        reader = ms.project

        def interrupted(capture):
            for i, row in enumerate(reader(capture)):
                if i == 3:
                    raise KeyboardInterrupt
                yield row

        with closing(sqlite3.connect(self.db)) as conn:
            aggregate = ms.Aggregator(conn)
            with patch.object(ms, "project", side_effect=interrupted), self.assertRaises(KeyboardInterrupt):
                aggregate.add(feed, batch=2)
            self.assertEqual(conn.execute("SELECT next_row,complete FROM ms_capture").fetchone(), (2, 0))
            with self.assertRaisesRegex(ValueError, "incomplete"):
                list(aggregate.selected([feed]))
        with closing(sqlite3.connect(self.db)) as conn:
            restarted = ms.Aggregator(conn)
            restarted.add(feed, batch=2)
            restarted.add(feed, batch=2)
            self.assertEqual([r["charter"] for r in restarted.selected([feed])], ["1", "2", "3", "4", "5"])
            self.assertEqual(conn.execute("SELECT count(*) FROM ms_observation").fetchone()[0], 5)

    def test_legal_identifier_union_and_authoritative_replacement(self):
        old = self.create("old", "reviewed-day", ["1", "2"])
        capped = self.create("workbook", "public-capped", ["2", "3"])
        full = self.create("full", "official-full", ["2", "4"])
        with closing(sqlite3.connect(self.db)) as conn:
            aggregate = ms.Aggregator(conn)
            for feed in (old, capped, full):
                aggregate.add(feed, batch=1)
            selected = {row["charter"]: row for row in aggregate.selected([old, capped])}
            self.assertEqual(set(selected), {"1", "2", "3"})
            self.assertEqual(selected["2"]["source"], "public-capped")
            self.assertEqual({r["charter"] for r in aggregate.selected([old, capped, full])}, {"2", "4"})

    def test_duplicate_batch_rolls_back_rows_and_progress(self):
        feed = self.create("bad", "public-capped", ["1", "2", "2", "3"])
        with closing(sqlite3.connect(self.db)) as conn:
            aggregate = ms.Aggregator(conn)
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                aggregate.add(feed, batch=2)
            self.assertEqual(conn.execute("SELECT next_row,complete FROM ms_capture").fetchone(), (2, 0))
            self.assertEqual(conn.execute("SELECT count(*) FROM ms_observation").fetchone()[0], 2)

    def test_a_changed_capture_cannot_inherit_the_old_checkpoint(self):
        feed = self.create("report", "public-capped", ["1", "2"])
        with closing(sqlite3.connect(self.db)) as conn:
            aggregate = ms.Aggregator(conn)
            aggregate.add(feed)
            feed.path.write_text("modified\n")
            with self.assertRaisesRegex(ValueError, "checksum"):
                aggregate.add(feed)
