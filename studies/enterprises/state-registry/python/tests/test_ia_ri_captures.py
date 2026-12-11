from collections import defaultdict
import hashlib
import json
from pathlib import Path
import unittest

from gvmt_registry.api import get_adapter
from gvmt_registry.site_export import apply_capture_promotions

RECEIPTS = Path(__file__).resolve().parents[1] / "receipts"


class IowaRhodeIslandCaptures(unittest.TestCase):
    def test_site_promotes_iowa_and_admits_distinct_rhode_island_cohort(self):
        promotions = json.loads((RECEIPTS / "published-capture-promotions.json").read_text())
        promotions = [item for item in promotions if item["state"] in {"IA", "RI"}]
        sources = defaultdict(list, IA=[{"key": "active", "rows": 351617}])
        apply_capture_promotions(sources, promotions)
        self.assertEqual([(item["key"], item["rows"]) for item in sources["IA"]], [("active", 354368)])
        self.assertEqual([(item["key"], item["rows"]) for item in sources["RI"]], [("weekly-new-entities", 11699)])
        self.assertEqual(json.loads((RECEIPTS / "iowa.json").read_text())["rows"], 351617)

    def test_weekly_metadata_and_typed_projection(self):
        path = RECEIPTS / "rhode-island-weekly-20261206.json"
        receipt = json.loads(path.read_text())
        self.assertEqual(len(receipt["files"]), 31)
        self.assertEqual(sum(item["accepted"] for item in receipt["files"]), 11699)
        self.assertEqual(sum(item["rejected"] for item in receipt["files"]), 1)
        self.assertEqual(receipt["distinct_registry_ids"], 8213)
        promotion = next(item for item in json.loads((RECEIPTS / "published-capture-promotions.json").read_text()) if item["state"] == "RI")
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), promotion["sha256"])
        ri = get_adapter("RI")
        source = ri.source("weekly-new-entities")
        record = ri.project(source, {"corp_id": "001", "source_record_identifier": "2026-12-06:2", "agent": "hidden"})
        self.assertEqual(record.entity_key, "US-RI:registry:001")
        self.assertEqual(record.record_key, "source-row:2026-12-06:2")
        self.assertNotIn("hidden", repr(record))
