"""Parallel dispatch uses one lease per bundle and never certifies a gate."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from gvmt_registry.compiler import completeness, research_queue as queue


class ResearchQueueTests(unittest.TestCase):
    def setUp(self):
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.work = self.root / "work.sqlite"
        self.queue = self.root / "queue.sqlite"
        with closing(sqlite3.connect(self.work)) as work, work:
            work.executescript(completeness.SCHEMA)
            work.execute("INSERT INTO setting VALUES ('as_of', '2026-12-07')")
            work.execute("INSERT INTO input VALUES (1, 'registry-sqlite', 'fixture')")
            for state in ("AK", "CT"):
                for number in range(20):
                    subject = f"registry:{state}:{number}"
                    work.execute("INSERT INTO member VALUES (?,?)", (subject, subject))
                    work.execute("INSERT INTO company VALUES (?)", (subject,))
                    work.execute("INSERT INTO row_receipt VALUES (1,?,?,?,?)", (state, "fixture", str(number), subject))
            work.execute("INSERT INTO satisfied VALUES ('registry:AK:0', 'provenance')")
        with closing(sqlite3.connect(self.queue)) as db, closing(completeness._readonly(self.work)) as work:
            self.assertEqual(queue.initialize(db, work, "AK", 2, -1)["bundles"], 20)

    def claim(self, shard, worker, ttl=30):
        with closing(sqlite3.connect(self.queue)) as db, closing(completeness._readonly(self.work)) as work:
            return queue.claim(db, work, "AK", shard, worker, ttl)

    def test_parallel_workers_receive_disjoint_alaska_bundles(self):
        with ThreadPoolExecutor(2) as pool:
            alpha = pool.submit(self.claim, 0, "alpha")
            beta = pool.submit(self.claim, 1, "beta")
            claims = [alpha.result(), beta.result()]
        self.assertEqual(len({claim["task_id"] for claim in claims}), 2)
        for claim in claims:
            self.assertTrue(claim["subject"].startswith("registry:AK:"))
            self.assertEqual(claim["registry_records"], [("fixture", claim["subject"].rsplit(":", 1)[1])])
            self.assertIn("ownership", claim["questions"])
        with closing(sqlite3.connect(self.queue)) as db:
            self.assertEqual(sum(row["leased"] for row in queue.status(db, "AK")["shards"]), 2)

    def test_expired_lease_reassigned_and_only_verified_artifact_bytes_are_staged(self):
        with patch.object(queue.time, "time", return_value=100):
            stale = self.claim(0, "alpha", ttl=1)
        current = self.claim(0, "beta")
        self.assertEqual(stale["task_id"], current["task_id"])
        artifact = self.root / "record.txt"
        artifact.write_bytes(b"fixture record")
        path = self.root / "result.json"
        evidence = {"gate": "formation", "reference": "https://example.test/registry", "locator": "fixture row 1",
                    "artifact": artifact.name, "sha256": sha256(artifact.read_bytes()).hexdigest()}
        body = {"task_id": current["task_id"], "lease": current["lease"], "evidence": [evidence]}
        path.write_text(json.dumps(body), encoding="utf-8")
        with closing(sqlite3.connect(self.queue)) as db, closing(completeness._readonly(self.work)) as work:
            with self.assertRaises(ValueError):
                queue.submit(db, work, "alpha", path)
            artifact.write_bytes(b"modified bytes")
            with self.assertRaises(ValueError):
                queue.submit(db, work, "beta", path)
            artifact.write_bytes(b"fixture record")
            receipt = queue.submit(db, work, "beta", path)
            self.assertEqual(receipt["staged_receipts"], 1)
            self.assertEqual(queue.status(db, "AK")["staged_receipts"], 1)
            self.assertIn("formation", queue.unresolved(work, current["subject"]))
            with self.assertRaises(ValueError):
                queue.submit(db, work, "beta", path)

    def test_targeted_claim_requires_existing_state_member_and_assigned_shard(self):
        subject = "registry:AK:0"
        with closing(sqlite3.connect(self.queue)) as db, closing(completeness._readonly(self.work)) as work:
            shard = db.execute("SELECT shard FROM task WHERE subject=?", (subject,)).fetchone()[0]
            with self.assertRaises(ValueError):
                queue.claim(db, work, "AK", 1 - shard, "worker", 30, subject)
            with self.assertRaises(ValueError):
                queue.claim(db, work, "AK", shard, "worker", 30, "registry:CT:0")
            claim = queue.claim(db, work, "AK", shard, "worker", 30, subject)
            self.assertEqual(claim["subject"], subject)
            self.assertNotIn("provenance", claim["questions"])
            self.assertIsNone(queue.claim(db, work, "AK", shard, "other-worker", 30, subject))

    def test_release_keeps_original_id(self):
        first = self.claim(0, "alpha")
        with closing(sqlite3.connect(self.queue)) as db:
            queue.release(db, "alpha", first["task_id"], first["lease"])
        second = self.claim(0, "alpha")
        self.assertEqual(first["task_id"], second["task_id"])
        self.assertNotEqual(first["lease"], second["lease"])


if __name__ == "__main__":
    unittest.main()
