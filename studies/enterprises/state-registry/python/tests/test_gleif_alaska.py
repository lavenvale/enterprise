"""The Alaska LEI matcher must not join ambiguous or unsupported candidates."""

import unittest

from gvmt_registry.compiler.passes.gleif_alaska import reconcile


class GleifAlaskaTests(unittest.TestCase):
    @staticmethod
    def record(lei, **changes):
        return dict({"lei": lei * 20, "agreement": "name-agrees", "validation": "FULLY_CORROBORATED",
                     "status": "LAPSED", "formation": "2000-01-02", "locator": 2}, **changes)

    def test_lapsed_lei_does_not_create_status_or_inexact_formation_review(self):
        registry = {"A": {"subject": "registry:AK:US-AK:registry:A", "registry_reported_date": "2000-01-03"}}
        joins, reviews = [], []
        counts = reconcile({"A": [self.record("A")]}, registry, joins, reviews, "2026-12-07")
        self.assertEqual(counts["identity"], 1)
        self.assertEqual(counts["lapsed_lei_only"], 1)
        self.assertEqual([item["gate"] for item in reviews], ["identity"])

    def test_exact_formation_and_conflicts(self):
        registry = {k: {"subject": "registry:AK:US-AK:registry:" + k, "registry_reported_date": "2000-01-02"}
                    for k in "ABCD"}
        joins, reviews = [], []
        hits = {"A": [self.record("A", status="ISSUED")],
                "B": [self.record("B", agreement="name-conflict")],
                "C": [self.record("C")], "D": [self.record("C")]}
        counts = reconcile(hits, registry, joins, reviews, "2026-12-07")
        self.assertEqual(counts["identity"], 1)
        self.assertEqual(counts["formation"], 1)
        self.assertEqual(counts["manual_review_required"], 3)
        self.assertEqual([item["gate"] for item in reviews], ["identity", "formation"])

    def test_preserve_existing_join_even_for_exact_match(self):
        subject = "registry:AK:US-AK:registry:A"
        joins = [{"member": subject, "canonical": "company:cik:1"}]
        reviews = []
        registry = {"A": {"subject": subject, "registry_reported_date": "2000-01-02"}}
        counts = reconcile({"A": [self.record("A")]}, registry, joins, reviews, "2026-12-07")
        self.assertEqual(counts["prior_identity_preserved"], 1)
        self.assertEqual(len(joins), 1)
        self.assertFalse(reviews)


if __name__ == "__main__":
    unittest.main()
