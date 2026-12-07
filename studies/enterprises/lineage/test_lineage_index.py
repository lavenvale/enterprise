import importlib.util
import sys
from pathlib import Path

path = Path(__file__).with_name("build_index.py")
spec = importlib.util.spec_from_file_location("government_lineage_index", path)
lineage = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = lineage
spec.loader.exec_module(lineage)


def test_verified_directed_evidence_only_and_cycle_is_safe():
    graph = lineage.Frontier()
    source = "https://www.sec.gov/Archives/edgar/"
    graph.add("entity:past", "transaction", "1911", "year", "verified", source, "sale", "entity:middle", "assets")
    graph.add("entity:middle", "transaction", "2025-06", "month", "verified", source, "equity", "cik:0000000123", "acquisition")
    graph.add(
        "cik:0000000123", "transaction", "2026-06-01", "day", "verified", source, "company purchased an old brand", "entity:past", "assets"
    )
    graph.add("entity:unrelated", "transaction", "2025", "year", "lead", source, "proposed only", "cik:0000000123", "acquisition")
    graph.add("entity:abandoned", "transaction", "2025", "year", "verified", source, "abandoned", "cik:0000000123", "antitrust_event")
    assert list(graph.backward("cik:0000000123")) == [("entity:middle", 1), ("entity:past", 2)]
    assert graph.status("cik:0000000123", "closure") == "not_checked"
    assert graph.status("cik:0000000123", "pe") == "not_checked"


def test_seed_integration_keeps_roster_only_filers_and_proof_dated(tmp_path):
    study = path.parents[1]
    summary = lineage.export(study, tmp_path)
    assert summary["validated_seed_ciks"] == 9413
    assert summary["corroborated_exchange_ciks"] == 6001
    assert summary["recent_periodic_registrant_ciks"] == 8994
    assert summary["fully_documented"] == 0
    assert summary["lineage_edges"] > 115
    assert len(lineage.rows(study / "seed/naics-2022-sectors.csv")) == 20
