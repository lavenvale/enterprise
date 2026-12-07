"""Verify fail-closed completeness decisions through the actual CLI."""

import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

from gvmt_registry.compiler.completeness import DATASET, DATASET_GATES, GATES, STATES

STAMP = "2026-01-01"
ROOT = Path(__file__).resolve().parents[1]


class CompletenessTests(TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.graph = self.root / "graph.graphml"
        self.graph.write_text("""<graphml xmlns="http://graphml.graphdrawing.org/xmlns">
          <graph><node id="alpha"><data>PRIVATEPERSON</data></node><node id="beta"/></graph>
        </graphml>""")
        self.ledger = self.root / "registry.sqlite"
        self.seed(self.ledger, data=[("NY", "report", "record-1", "entity-1"), ("NY", "reports", "record-2", "entity-1")])

    def seed(self, ledger, data):
        with sqlite3.connect(ledger) as conn:
            conn.execute("CREATE TABLE registry_record (state, source_key, record_key, entity_key, payload)")
            conn.executemany("INSERT INTO registry_record VALUES (?,?,?,?, 'DO_NOT_COPY')", data)

    def invoke(self, *params):
        env = {**os.environ, "PYTHONPATH": str(ROOT / "pkg")}
        return subprocess.run(
            [sys.executable, "-m", "gvmt_registry.compiler.completeness", *map(str, params)],
            env=env,
            capture_output=True,
            text=True,
        )

    def audit(self, *args):
        return self.invoke(
            "audit", "--graph", self.graph, "--ledger", self.ledger, "--as-of", STAMP, "--work", self.root / "work.sqlite", *args
        )

    def ndjson(self, name, payload):
        path = self.root / name
        base = {"reference": "https://www.sec.gov/registries", "as_of": STAMP, "reviewer": "test-reviewer"}
        path.write_text("".join(json.dumps({**base, **item}) + "\n" for item in payload))
        return path

    def test_projected_provenance_and_page_resume(self):
        result = self.audit()
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["graph_nodes"], 2)
        self.assertEqual(report["registry_rows"], 2)
        self.assertEqual(report["registry_candidate_keys"], 1)
        self.assertEqual(report["candidate_count"], 3)
        self.assertEqual(report["canonical_companies"], 0)
        self.assertEqual(report["company_gates"]["formation"]["unresolved"], 3)
        self.assertNotIn("entity-1", result.stdout)
        self.assertNotIn("PRIVATEPERSON", result.stdout)
        path = self.root / "work.sqlite"
        self.assertNotIn(b"PRIVATEPERSON", path.read_bytes())
        self.assertNotIn(b"DO_NOT_COPY", path.read_bytes())
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        first = self.invoke("queue", "--work", path, "--limit", 1)
        cursor = json.loads(first.stdout)["cursor"]
        next_page = self.invoke("queue", "--work", path, "--limit", 1, "--after", cursor)
        self.assertGreater(json.loads(next_page.stdout)["cursor"], cursor)
        dataset = self.invoke("queue", "--work", path, "--dataset")
        self.assertEqual(json.loads(dataset.stdout)["remaining"], list(DATASET_GATES))
        refusal = self.audit()
        self.assertEqual(refusal.returncode, 2)

    def test_explicit_duplicate_and_unsupported_waiver_block(self):
        second = self.root / "duplicate.sqlite"
        self.seed(second, data=[("NY", "report", "record-1", "other-entity")])
        joins = self.ndjson(
            "joins",
            [
                {"member": "graph:alpha", "canonical": "company:one"},
                {"member": "graph:alpha", "canonical": "company:one"},
            ],
        )
        review = self.ndjson("reviews", [{"subject": "graph:beta", "gate": "formation", "status": "not_applicable"}])
        result = self.audit("--ledger", second, "--joins", joins, "--reviews", review)
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["registry_rows"], 3)
        self.assertEqual(report["registry_record_identities"], 2)
        self.assertEqual(report["issues"]["duplicate_source_identity"], 1)
        self.assertEqual(report["issues"]["duplicate_or_conflicting_join"], 1)
        self.assertEqual(report["issues"]["invalid_review"], 1)

    def test_pass_requires_all_explicit_reviews_and_canonical_assignments(self):
        with sqlite3.connect(self.ledger) as conn:
            conn.execute("DELETE FROM registry_record")
            conn.executemany(
                "INSERT INTO registry_record VALUES (?,?,?,?, '')", [(state, "report", "opaque", "subject") for state in STATES]
            )
        subjects = ["graph:alpha", "graph:beta", *["registry:" + state + ":subject" for state in STATES]]
        joins = self.ndjson("joins", [{"member": member, "canonical": "company:reviewed-" + str(i)} for i, member in enumerate(subjects)])
        review = self.ndjson(
            "reviews",
            [
                {
                    "subject": "company:reviewed-" + str(i),
                    "gate": gate,
                    **({"status": "not_applicable", "rationale": "private-unlisted"} if gate == "sec" else {"status": "verified"}),
                }
                for i in range(len(subjects))
                for gate in GATES
            ]
            + [
                {"subject": DATASET, "gate": gate, "status": "verified", "coverage_start": "1776-01-01", "coverage_through": STAMP}
                for gate in DATASET_GATES
            ],
        )
        result = self.audit("--joins", joins, "--reviews", review)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        report = json.loads(result.stdout)
        self.assertTrue(report["complete"])
        self.assertEqual(report["canonical_companies"], 52)
        self.assertEqual(report["states_with_registry_rows"], 50)
