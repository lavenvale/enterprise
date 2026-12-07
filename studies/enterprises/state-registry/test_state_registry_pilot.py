import json
import unittest
from pathlib import Path

from corporate_ownership_graph import expand
from state_registry import ADAPTERS, CATALOG, normalize, request_url

HERE = Path(__file__).resolve().parent


class RegistryTests(unittest.TestCase):
    def test_catalog_and_projections(self):
        self.assertEqual(len(CATALOG), 50)
        for state in ADAPTERS:
            self.assertIn("$limit", request_url(state, 10, "001t000000WmwmuAAB" if state == "CT" else "123").replace("%24", "$"))
            self.assertNotIn("address", request_url(state, 10, "001t000000WmwmuAAB" if state == "CT" else "123"))
        # Unsupported registries are never hit by this sampler.
        with self.assertRaises(KeyError):
            request_url("CA", 10, None)
        with self.assertRaises(ValueError):
            request_url("NY", 10, "1' OR 1=1")

    def test_roles_cannot_become_ownership(self):
        row = normalize("OR", {"registry_number": "123", "business_name": "Example LLC", "registered_agent": "Agent Inc."})
        self.assertNotIn("registered_agent", row)
        for state in ("co", "ct", "ny", "or"):
            source = json.loads((HERE / f"{state}-pilot.json").read_text())
            self.assertTrue(source["records"])
            self.assertEqual(source["ownership_edges"], [])

    def test_dated_recursive_joint_venture(self):
        data = json.loads((HERE / "ownership.json").read_text())
        full = expand(data, [data["roots"][0]])
        self.assertEqual(len(full["entities"]), 6)
        self.assertEqual(len(full["observations"]), 8)
        dated = expand(data, ["DISCLOSED:DE:dgd-holdings"], "2025-01-01")
        self.assertEqual([edge["percent"] for edge in dated["observations"]], [50, 50])
        self.assertEqual(expand(data, data["roots"], "2026-01-01")["observations"], [])

    def test_cycle_terminates_and_both_edges_survive(self):
        data = {
            "entities": {"a": "A", "b": "B"},
            "sources": {"i": "https://example.com/report"},
            "claims": [
                ["a", "b", "member", "2025-01-01", 20, "i", "p. 1"],
                ["b", "a", "member", "2025-01-01", 30, "i", "p. 2"],
            ],
        }
        self.assertEqual(len(expand(data, ["a"])["observations"]), 2)
