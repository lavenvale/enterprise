from collections import defaultdict
import unittest

from gvmt_registry.site_export import apply_capture_promotions


class PromotionTests(unittest.TestCase):
    def test_replaces_only_named_source_and_cannot_be_applied_twice(self):
        sources = defaultdict(list, {"NY": [{"key": "active", "rows": 10}, {"key": "all-filings", "rows": 9}]})
        receipt = {
            "state": "NY",
            "key": "active",
            "prior_rows": 10,
            "rows": 99,
            "status": "Published active source",
            "official_revision": "2026-12-07",
            "evidence": "https://github.com/lavenvale/government/actions/runs/1",
            "sha256": "0" * 64,
        }
        apply_capture_promotions(sources, [receipt])
        self.assertEqual(sum(row["rows"] for row in sources["NY"]), 108)
        with self.assertRaisesRegex(ValueError, "does not reconcile"):
            apply_capture_promotions(sources, [receipt])
