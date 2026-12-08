from collections import defaultdict
import json
from pathlib import Path
import unittest

from gvmt_registry.site_export import apply_capture_promotions


PROJECT = Path(__file__).resolve().parents[1]


class FloridaPromotionTests(unittest.TestCase):
    def test_only_the_verified_quarterly_count_is_promoted(self):
        receipts = PROJECT / "receipts"
        pin = json.loads((receipts / "florida-sqlite-2026-12-07.json").read_text())
        batch = json.loads((receipts / "published-capture-promotions.json").read_text())
        selected, = [item for item in batch if item["state"] == "FL"]
        self.assertEqual(selected["key"], "quarterly-master")
        self.assertEqual(selected["rows"], sum(item["rows"] for item in pin["parts"]))
        self.assertEqual(selected["rows"], pin["unique_registry_ids"])
        self.assertEqual(selected["sha256"], pin["archive_sha256"])
        self.assertEqual(pin["off_partition_ids"], 0)
        self.assertEqual(len(pin["parts"]), 10)
        self.assertIn("/receipts/florida-sqlite-2026-12-07.json", selected["evidence"])
        entries = defaultdict(list)
        apply_capture_promotions(entries, [selected])
        self.assertEqual(entries["FL"][0]["rows"], 12_987_594)
        self.assertNotIn("payload", entries["FL"][0])
