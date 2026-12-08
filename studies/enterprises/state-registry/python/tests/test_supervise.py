import json
import os
import tempfile
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from email.message import Message
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlsplit

from gvmt_registry import get_adapter
from gvmt_registry.collection.concurrency import ThroughputController
from gvmt_registry.retry import MANUAL_HOLD, retry_at
from gvmt_registry.supervise import publisher_lease, publisher_shards, read_host_hold, run, run_processes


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


    def test_ten_workers_run_together_by_default(self):
        barrier = Barrier(10)
        items = [(SimpleNamespace(profile=SimpleNamespace(code=str(i))),
                  SimpleNamespace(key="entities", url=f"https://publisher{i}.example/entities")) for i in range(10)]

        def capture(*args):
            barrier.wait(timeout=5)
            return {"status": "progress", "new_rows": 10}

        with tempfile.TemporaryDirectory() as tmp, patch("gvmt_registry.supervise.collect", capture):
            self.assertTrue(all(x["status"] == "progress" for x in run(Path(tmp), items)))

    def test_publisher_cooldown_carries_across_siblings_and_passes(self):
        inputs = jobs(("CT", "filings"), ("CT", "entities"))
        exc = HTTPError(inputs[0][1].url, 429, "Too Many Requests", {"retry-after": " 7200 "}, None)
        with tempfile.TemporaryDirectory() as tmp, patch("gvmt_registry.supervise.ingest_api", side_effect=exc) as capture:
            root = Path(tmp)
            rows = run(root, inputs, adaptive=True)
            self.assertTrue(rows[1]["deferred"])
            self.assertEqual(rows[1]["retry_after"], rows[0]["retry_after"])
            self.assertEqual(run(root, inputs[1:])[0]["reason"], "publisher cooldown")
            self.assertEqual(run_processes(root, inputs[1:])[0]["retry_after"], rows[0]["retry_after"])
            self.assertEqual(capture.call_count, 1)

    def test_header_cases_do_not_shorten_holds(self):
        now = datetime(2026, 12, 7, 12, tzinfo=UTC)
        def error(headers):
            return HTTPError("https://example.test", 429, "Limited", headers, None)

        self.assertEqual(retry_at(error({"Retry-After": "9" * 5000}), now, 1), MANUAL_HOLD)
        self.assertEqual(retry_at(error({"Retry-After": "0" * 5000 + "7200"}), now, 1), now + timedelta(hours=2))
        for header in ({}, {"Retry-After": "-100"}, {"Retry-After": "nonsense"}):
            with self.subTest(header=header):
                self.assertEqual(retry_at(error(header), now, 9), now + timedelta(hours=6))
        headers = Message()
        headers["Retry-After"] = "7200"
        headers["Retry-After"] = "Mon, 07 Dec 2026 16:00:00 GMT"
        self.assertEqual(retry_at(error(headers), now, 1), now + timedelta(hours=4))

    def test_virtual_clock_does_not_resume_before_hold(self):
        original = datetime(2026, 12, 7, 12, tzinfo=UTC)

        class Clock(datetime):
            instant = original

            @classmethod
            def now(cls, tz=None):
                return cls.instant

        items = jobs(("CT", "filings"), ("CT", "entities"))
        too_many = HTTPError(items[0][1].url, 429, "Limited", {"Retry-After": "7201"}, None)
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("gvmt_registry.supervise.datetime", Clock),
            patch("gvmt_registry.supervise.ingest_api", side_effect=[too_many, {"done": False}]) as ingest,
        ):
            root = Path(tmp)
            run(root, items[:1])
            Clock.instant = original + timedelta(seconds=7200)
            self.assertTrue(run(root, items[1:])[0]["deferred"])
            self.assertEqual(ingest.call_count, 1)
            Clock.instant += timedelta(seconds=1)
            self.assertEqual(run(root, items[1:])[0]["status"], "progress")
            self.assertEqual(ingest.call_count, 2)

    def test_active_shared_publisher_lease_does_not_block_other_hosts(self):
        items = jobs(("CT", "filings"), ("CO", "filings"))
        with tempfile.TemporaryDirectory() as tmp, patch(
            "gvmt_registry.supervise.ingest_api", return_value={"done": False, "source_rows": 1},
        ) as capture:
            root = Path(tmp)
            with publisher_lease(root, urlsplit(items[0][1].url).hostname):
                rows = run(root, items, workers=2)
            self.assertTrue(rows[0]["deferred"])
            self.assertEqual(rows[1]["status"], "progress")
            self.assertEqual(capture.call_count, 1)

    def test_projected_downloader_persists_and_reuses_hold(self):
        from importlib.util import module_from_spec, spec_from_file_location

        path = Path(__file__).parents[1] / "tools" / "projected_socrata.py"
        spec = spec_from_file_location("projected_socrata", path)
        projected = module_from_spec(spec)
        spec.loader.exec_module(projected)
        response = HTTPError("https://data.ct.gov", 429, "Limited", {"Retry-After": "Sat, 07 Dec 2030 16:00:00 GMT"}, None)
        with tempfile.TemporaryDirectory() as tmp, patch.object(projected, "fetch", side_effect=response) as fetch:
            root = Path(tmp)
            with self.assertRaisesRegex(RuntimeError, "deferred until"):
                projected.download("CT-master", root, 10, 1)
            self.assertEqual(read_host_hold(root, "data.ct.gov"), "2030-12-07T16:00:00+00:00")
            with self.assertRaisesRegex(RuntimeError, "no requests made"):
                projected.download("CT-master", root, 10, 1)
            self.assertEqual(fetch.call_count, 1)
            row = run(root, jobs(("CT", "entities")))[0]
            self.assertTrue(row["deferred"])
            self.assertEqual(row["retry_after"], "2030-12-07T16:00:00+00:00")

    def test_bounded_throughput_feedback(self):
        control = ThroughputController(10)
        self.assertEqual(control.limit, 2)
        self.assertEqual(control.observe(100), 3)
        self.assertEqual(control.observe(133), 4)
        self.assertLess(control.observe(72), 4)
        for _ in range(20):
            control.observe(100)
        self.assertEqual(control.limit, 10)
        self.assertEqual(control.observe(0, congested=True), 5)
        self.assertEqual(control.observe(0), 5)
        one_host = ThroughputController(1)
        self.assertEqual(one_host.observe(1000), 1)


    def test_shards_keep_shared_publisher_in_one_process(self):
        inputs = jobs(("CO", "filings"), ("CT", "filings"), ("CO", "entities"), ("CT", "entities"))
        self.assertEqual(publisher_shards(inputs, 8), [[0, 2], [1, 3]])
        self.assertEqual(publisher_shards(inputs, 1), [[0, 2, 1, 3]])

    def test_spawned_processes_own_adaptive_pools_and_resume_receipts(self):
        inputs = jobs(("CO", "filings"), ("CT", "filings"), ("CO", "entities"))
        until = (datetime.now(UTC) + timedelta(hours=2)).isoformat()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cooldowns = {urlsplit(source.url).hostname: until for _, source in inputs}
            (root / "publisher-cooldowns.json").write_text(json.dumps(cooldowns))
            with patch("gvmt_registry.supervise.cpu_workers", return_value=2):
                outcomes = run_processes(root, inputs, threads=3)
            self.assertEqual([(r["state"], r["source"]) for r in outcomes],
                             [("CO", "filings"), ("CT", "filings"), ("CO", "entities")])
            self.assertTrue(all(r["deferred"] and r["retry_after"] == until for r in outcomes))
            receipt = json.loads((root / "latest-workers.json").read_text())
            self.assertEqual(receipt["process_ceiling"], 2)
            self.assertEqual(receipt["thread_ceiling"], 3)
            workers = receipt["worker_processes"]
            self.assertEqual(len({r["pid"] for r in workers}), 2)
            self.assertTrue(all(r["pid"] != os.getpid() and r["adaptive"] for r in workers))
