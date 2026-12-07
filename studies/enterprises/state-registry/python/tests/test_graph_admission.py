import unittest

from gvmt_registry.compiler.passes.graph_admission import validate


def reviewed():
    return {
        "reviewer": "research-review",
        "conflicting_evidence": False,
        "evidence": [
            {
                "url": "https://example.org/source",
                "record_date": "2020-03-01",
                "record_locator": "Filed exhibit 2",
                "class": "official-filing",
            }
        ],
    }


class GraphAdmissionTests(unittest.TestCase):
    def test_separation_requires_evidence_of_an_independent_successor(self):
        proposal = reviewed() | {
            "action": "separation",
            "kind": "spin-off",
            "effective_on": "2020-03-01",
            "date_basis": "effective",
            "roles": {"parent": ["company:a"], "independent_successor": ["company:b"]},
            "legal_effect": "parent_continues",
            "reviewed_parties": ["company:a", "company:b"],
        }
        r = validate([proposal], ["company:a"])
        self.assertEqual(r["blocking_questions"], {"conflicts_and_frontier": 1})
        self.assertIn("company:b", r["private_frontier"])
        node = reviewed() | {
            "action": "add_node",
            "entity": "company:b",
            "entity_type": "legal_entity",
            "jurisdiction": "DE",
            "reviewed_parties": ["company:b"],
        }
        r = validate([node, proposal], ["company:a"])
        self.assertEqual(r["blocked_proposals"], 0)
        self.assertFalse(r["applied_to_graph"])

    def test_duplicate_and_announced_merger_are_not_applied(self):
        project = reviewed() | {
            "action": "merge",
            "kind": "statutory-merger",
            "roles": {"absorbed": ["company:a"], "survivor": ["company:b"]},
            "effective_on": "2020-03-01",
            "date_basis": "effective",
            "legal_effect": "predecessors_absorbed",
            "reviewed_parties": ["company:a", "company:b"],
        }
        r = validate([project, project, project | {"date_basis": "announced", "effective_on": "2020-03-02"}], ["company:a", "company:b"])
        self.assertEqual(r["blocking_questions"], {"conflicts_and_frontier": 1, "date": 1})
