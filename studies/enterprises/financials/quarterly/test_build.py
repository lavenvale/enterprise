import runpy
import unittest
from decimal import Decimal
from pathlib import Path

BUILD = runpy.run_path(str(Path(__file__).with_name("build.py")))
ROOT = BUILD["ROOT"]
read = BUILD["read"]
window = BUILD["window"]


class QuarterlyTests(unittest.TestCase):
    def test_quote_arithmetic_and_no_price_on_release(self):
        rows = read(ROOT / "pe-at-dated-closes.csv")
        self.assertEqual(len(rows), 26)
        self.assertEqual(sum(bool(r["pe_ratio"]) for r in rows), 21)
        for r in rows:
            if r["pe_ratio"]:
                self.assertEqual(r["status"], "ttm_known_at_dated_close")
                self.assertEqual(len(r["period_ends"].split(";")), 4)
                self.assertEqual(round(Decimal(r["close"]) / Decimal(r["ttm_eps"]), 6), Decimal(r["pe_ratio"]))
        for r in read(ROOT / "events.csv"):
            if r["event_type"] != "documented market close":
                self.assertFalse(r["market_date"] or r["market_close"] or r["pe_ratio"])
            elif r["pe_ratio"]:
                self.assertEqual(r["date"], r["market_date"])

    def test_block_same_day_without_evidence(self):
        r = dict(period_end="2026-09-30", published="2026-10-13", event_type="direct release")
        self.assertEqual(window([r], "2026-10-13")[1], "same_day_disclosure_order_unverified")
        self.assertEqual(window([r], "2026-10-12")[1], "no_eps_available")

    def test_jpm_premarket_release_and_googl_class_exclusion(self):
        rows = read(ROOT / "pe-at-dated-closes.csv")
        jpm = next(r for r in rows if r["symbol"] == "JPM" and r["date"] == "2026-10-13")
        self.assertEqual(jpm["pe_ratio"], "13.902265")
        self.assertIn("065582", jpm["same_day_timing_source"])
        self.assertTrue(all(not r["pe_ratio"] for r in rows if r["symbol"] == "GOOGL"))


if __name__ == "__main__":
    unittest.main()
