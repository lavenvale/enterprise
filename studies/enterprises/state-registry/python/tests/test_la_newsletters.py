"""Offline tests: all specimens and identifiers are synthetic."""

import hashlib
import json
import unittest
from datetime import date, timedelta

from gvmt_registry.states.la_newsletters import CATALOG_URL, ISSUE_BASE, LIMIT, build_receipt, issue_date_from_catalog, project_issue

URL = ISSUE_BASE + "NewCorp_20000111.txt"
CATALOG = f'<p><a href="{URL}">NewCorp_20000111</a></p>'.encode()
SYNTHETIC = (
    b"New Domestic Filings: 1/3/2000 to 1/10/2000\n"
    b"Domestic Charters:\n"
    b"00000001A  1/6/2000  SYNTHETIC TEST NAME \x81   SYNTHETIC ADDRESS\n"
    b"Foreign Charters:\n"
    b"00000002B  1/9/2000  SYNTHETIC FOREIGN NAME   SYNTHETIC ADDRESS\n"
)


class LouisianaNewsletterTests(unittest.TestCase):
    def project(self, payload=SYNTHETIC):
        stated_issue = issue_date_from_catalog(CATALOG, URL, 2000)
        return project_issue(payload, stated_issue, URL)

    def test_projects_only_allowed_fields_and_keeps_dates_distinct(self):
        got = self.project()
        self.assertEqual(got["issue_date"], "2000-01-11")
        self.assertEqual(got["stated_report_end"], "2000-01-10")
        self.assertEqual(got["row_count"], 2)
        self.assertEqual(got["class_counts"], {"domestic": 1, "foreign": 1})
        self.assertEqual(
            got["filings"][0], {"registry_identifier": "00000001A", "filed_on": "2000-01-06", "charter_class": "domestic"}
        )
        self.assertNotIn("SYNTHETIC", json.dumps(got))
        self.assertNotIn("effective_on", json.dumps(got))

    def test_requires_exact_publisher_link(self):
        self.assertEqual(issue_date_from_catalog(CATALOG, URL, 2000), date(2000, 1, 11))
        for candidate in (
            ISSUE_BASE + "NewCorp_20000104.txt",
            URL.replace("corafiles.sos.la.gov", "example.com"),
            URL + "?download=1",
        ):
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                issue_date_from_catalog(CATALOG, candidate, 2000)

    def test_stops_on_unknown_format_or_unclassified_duplicate_row(self):
        for payload in (
            SYNTHETIC.replace(b"Domestic Charters:\n", b"", 1),
            SYNTHETIC.replace(b"00000002B", b"00000001A"),
            SYNTHETIC.replace(b"1/6/2000", b"1/1/2000"),
            SYNTHETIC.replace(b"1/10/2000", b"1/12/2000"),
            SYNTHETIC.replace(b"1/6/2000", b"1/6/\x812000"),
            b"<html>Access required</html>",
        ):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                self.project(payload)

    def test_catalog_provenance_preserves_exact_year_and_hash(self):
        got = build_receipt(CATALOG, SYNTHETIC, URL, 2000)
        self.assertEqual(got["catalog_year"], 2000)
        self.assertEqual(got["catalog_url"], CATALOG_URL + "?yr=2000")
        self.assertEqual(got["catalog_sha256"], hashlib.sha256(CATALOG).hexdigest())
        with self.assertRaisesRegex(ValueError, "catalog year"):
            build_receipt(CATALOG, SYNTHETIC, URL, 1999)

    def test_only_exact_reviewed_delayed_releases_are_allowed(self):
        for index, start, end in (
            (date(2020, 8, 31), "8/18/2020", "8/25/2020"),
            (date(2020, 8, 3), "7/21/2020", "7/28/2020"),
        ):
            issue_url = ISSUE_BASE + f"NewCorp_{index:%Y%m%d}.txt"
            payload = (
                f"New Domestic Filings: {start} to {end}\n"
                f"Domestic Charters:\n"
                f"00000001A  {end}  SYNTHETIC TEST NAME   SYNTHETIC ADDRESS\n"
            ).encode()
            with self.subTest(index=index):
                self.assertEqual(project_issue(payload, index, issue_url)["row_count"], 1)
                with self.assertRaisesRegex(ValueError, "stale"):
                    project_issue(payload, index + timedelta(days=1), issue_url)
        with self.assertRaisesRegex(ValueError, "stale"):
            project_issue(SYNTHETIC, date(2000, 1, 15), ISSUE_BASE + "NewCorp_20000115.txt")
        self.assertEqual(project_issue(SYNTHETIC, date(2000, 1, 14), ISSUE_BASE + "NewCorp_20000114.txt")["row_count"], 2)

    def test_bounds_payloads(self):
        with self.assertRaises(ValueError):
            self.project(b" " * (LIMIT + 1))
        with self.assertRaises(ValueError):
            issue_date_from_catalog(b" " * (LIMIT + 1), URL, 2000)

    def test_redirect_handler_declines_redirect(self):
        from gvmt_registry.states.la_newsletters import _NoRedirect

        self.assertIsNone(_NoRedirect().redirect_request(None, None, 302, "Moved", None, "https://example.com/"))


if __name__ == "__main__":
    unittest.main()
