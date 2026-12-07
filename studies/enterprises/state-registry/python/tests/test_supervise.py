import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Barrier
from unittest.mock import patch
from urllib.error import HTTPError

from gvmt_registry import get_adapter
from gvmt_registry.supervise import retry_at, run


def jobs(*items):
    return [(a, a.source(source)) for code, source in items if (a := get_adapter(code))]


class SupervisorTests(unittest.TestCase):
    def test_parallel_hosts_and_independent_retry(self):
        barrier = Barrier(2)

        def capture(store, adapter, source, **opts):
            barrier.wait(timeout=5)
            if adapter.profile.code == "CT":
                raise HTTPError(source.url, 503, "Unavailable", {"Retry-After": "7200"}, None)
            return {"done": False, "source_rows": 10}

        with tempfile.TemporaryDirectory() as tmp, patch("gvmt_registry.supervise.ingest_api", capture):
            result = run(Path(tmp), jobs(("CT", "filings"), ("CO", "filings")), workers=2)
        self.assertEqual([x["status"] for x in result], ["retry", "progress"])
        self.assertEqual(result[1]["checkpoint"]["source_rows"], 10)
        self.assertGreater(datetime.fromisoformat(result[0]["retry_after"]), datetime.now(UTC) + timedelta(minutes=119))

    def test_access_block_not_retried_without_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            feed = jobs(("CT", "filings"))
            with patch("gvmt_registry.supervise.ingest_api", side_effect=ValueError("Schema changed")) as collect:
                result = run(root, feed)
                self.assertEqual(result[0]["status"], "blocked")
                result = run(root, feed)
                self.assertTrue(result[0]["deferred"])
                self.assertEqual(collect.call_count, 1)
                run(root, feed, recheck=True)
                self.assertEqual(collect.call_count, 2)

    def test_retry_after_supports_http_date_and_delay(self):
        start = datetime(2026, 12, 7, 12, tzinfo=UTC)
        for header in ("7200", "Mon, 07 Dec 2026 14:00:00 GMT"):
            with self.subTest(header=header):
                exc = HTTPError("https://example.test", 429, "Too Many Requests", {"Retry-After": header}, None)
                self.assertEqual(retry_at(exc, start, 1), start + timedelta(hours=2))

    def test_filing_source_uses_system_ids_in_identity_and_cursor(self):
        from urllib.parse import parse_qs, urlsplit

        from gvmt_registry.transport import page_url

        for code in ("CO", "CT"):
            adapter = get_adapter(code)
            source = adapter.source("filings")
            fields = source.fields
            records = [
                adapter.project(source, {
                    fields["filing_identifier"]: "same-filing",
                    fields["registry_identifier"]: "1234",
                    fields["source_record_identifier"]: row,
                })
                for row in ("row-x~y", "row-x~z")
            ]
            self.assertNotEqual(records[0].record_key, records[1].record_key)
            self.assertEqual(records[0].entity_key, records[1].entity_key)
            query = parse_qs(urlsplit(page_url(source, 25, "row-x~z")).query)
            self.assertEqual(query["$order"], [":id"])
            self.assertIn(":id > 'row-x~z'", query["$where"][0])
            with self.assertRaises(ValueError):
                page_url(source, 25, "row-x~z' OR 'a")
