"""Offline regression tests: no corporate host is hit by the suite."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from capture import Collector, Response, hostname, read_reviews, request
from inventory import connect, prepare, queue


class IssuerTests(unittest.TestCase):
    def test_real_roster_order_and_pilot(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as work, connect(Path(work) / "pilot.sqlite") as db:
            prepare(db, root)
            ordered = list(queue(db, 12_000))
            dates = [r["formation_day"] for r in ordered if r["formation_day"]]
            self.assertEqual(dates, sorted(dates, reverse=True))
            self.assertTrue(all(r["formation_day"] is None for r in ordered[len(dates) :]))
            self.assertGreater(db.execute("SELECT count(*) FROM issuer WHERE formation_status='unknown'").fetchone()[0], 9000)
            read_reviews(db, Path(__file__).with_name("reviewed-pilot.json"))
            prepare(db, root)
            reviewed = list(queue(db, 100, True))
            self.assertEqual(len(reviewed), 5)
            self.assertEqual(set(json.loads(reviewed[0]["reviewed_endpoints"])), {"investor", "earnings", "news", "history"})

    def test_explicit_robots_and_wildcard_hold(self):
        response = Response(200, {"content-type": "text/plain"}, b"User-agent: *\nDisallow: /staff\nDisallow: /*.pdf$\n")
        with patch("capture.time.sleep"):
            fetch = unittest.mock.Mock(return_value=response)
            collector = Collector(fetch)
            self.assertEqual(collector.inspect("https://example.org/staff/page")[0], "robots_disallowed")
            self.assertEqual(collector.inspect("https://example.org/results/annual.pdf")[0], "robots_disallowed")
            self.assertEqual(fetch.call_count, 1)

    def test_only_lowercase_supported_receipts_no_cross_host_follow(self):
        html = b"""<title>Example IR</title><a href='/earnings'>Quarterly results</a>
        <a href='https://another.org/investors'>Investor relations</a>"""
        with patch("capture.time.sleep"):
            fetch = unittest.mock.Mock(side_effect=[Response(404, {}, b""), Response(200, {"content-type": "text/html"}, html)])
            state, detail = Collector(fetch).inspect("https://example.org/")
        self.assertEqual(state, "captured_receipt")
        self.assertEqual(detail["candidate_links"], {"https://example.org/earnings": ["earnings"]})
        self.assertEqual(len(detail["sha256"]), 64)
        self.assertEqual(fetch.call_count, 2)

    def test_denied_robots_meta_redirect_and_backoff(self):
        with patch("capture.time.sleep"):
            denied = Collector(lambda *_: Response(403, {}, b""))
            self.assertEqual(denied.inspect("https://example.org/")[0], "robots_unconfirmed")
            for response, status in [
                (Response(403, {}, b""), "access_restricted"),
                (Response(301, {"location": "https://another.example/"}, b""), "redirect_requires_review"),
                (Response(429, {}, b""), "publisher_backoff"),
                (Response(200, {"x-robots-tag": "noai"}, b""), "publisher_opt_out"),
                (Response(200, {"content-type": "text/html"}, b'<meta name="robots" content="noarchive">'), "publisher_opt_out"),
            ]:
                fetch = unittest.mock.Mock(side_effect=[Response(404, {}, b""), response])
                collector = Collector(fetch)
                self.assertEqual(collector.inspect("https://example.org/")[0], status)
                if status == "publisher_backoff":
                    self.assertEqual(collector.inspect("https://example.org/news")[0], status)
                self.assertEqual(fetch.call_count, 2)

    def test_private_destination_is_not_opened(self):
        with self.assertRaises(ValueError):
            hostname("https://127.0.0.1/")
        addresses = [(2, 1, 6, "", ("169.254.169.254", 443))]
        with patch("capture.socket.getaddrinfo", return_value=addresses), patch("capture.http.client.HTTPSConnection") as connect_http:
            with self.assertRaisesRegex(ValueError, "nonpublic_address"):
                request("https://example.org/")
            connect_http.assert_not_called()


if __name__ == "__main__":
    unittest.main()
