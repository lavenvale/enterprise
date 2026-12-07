"""Validate checked-in seed files without download."""

import csv
import gzip
import json
import unittest
from pathlib import Path

HERE = Path(__file__).parent


def rows(name):
    p = HERE / name
    opener = gzip.open if name.endswith(".gz") else open
    with opener(p, "rt", newline="") as f:
        return list(csv.DictReader(f))


class SeedTest(unittest.TestCase):
    def test_population_units(self):
        m = json.loads((HERE / "manifest.json").read_text())
        securities = rows("exchange-securities.csv.gz")
        non_test = [r for r in securities if r["security_class"] != "test"]
        linked = {r["cik"] for r in non_test if r["cik"]}
        periodic = rows("periodic-registrants.csv.gz")
        filings = {r["cik"] for r in periodic}
        roster = rows("cik-roster.csv.gz")
        ciks = {r["cik"] for r in roster}
        self.assertEqual(len(roster), len(ciks))
        self.assertEqual(len(periodic), len(filings))
        self.assertEqual(linked | filings, ciks)
        self.assertEqual(len(linked & filings), m["intersection_ciks"])
        self.assertEqual(len(non_test), m["non_test_directory_securities"])
        self.assertEqual(sum(not r["cik"] for r in non_test), m["unlinked_non_test_directory_securities"])
        self.assertFalse(any(r["cik"] for r in securities if r["security_class"] == "test"))
        self.assertTrue(all(len(c) == 10 and c.isdigit() for c in ciks))

    def test_venue_and_taxonomy(self):
        venues = rows("national-venues.csv")
        self.assertEqual(len(venues), 29)
        v = {r["directory_code"]: r for r in venues if r["directory_code"]}
        self.assertGreater(int(v["TXSE"]["non_etf_unclassified"]), 0)
        self.assertIn("dual", v["XNYS_TEXAS"]["scope_notes"])
        sectors = rows("naics-2022-sectors.csv")
        self.assertEqual(len(sectors), 20)
        self.assertEqual({r["seed_issuer_coverage"] for r in sectors}, {"not_established"})
        self.assertIn("92", {r["naics_2022_sector"] for r in sectors})
        observed = rows("sic-observations.csv.gz")
        self.assertEqual(len({r["cik"] for r in observed}), len(observed))
        latest = json.loads((HERE / "manifest.json").read_text())["quarter_coverage"]["2026Q4"]
        self.assertEqual(latest["latest_observed_filing_date"], "2026-12-04")


if __name__ == "__main__":
    unittest.main()
