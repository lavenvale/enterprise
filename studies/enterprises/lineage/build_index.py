"""Build a deterministic company research frontier from sourced identities and events."""

import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict, deque
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

CHECKS = (
    "identity",
    "activity",
    "formation",
    "predecessor",
    "transaction",
    "closure",
    "sector",
    "revenue",
    "profit",
    "pe",
)
CHECK_GROUP = {
    "listing": "activity",
    "filing": "activity",
    "regulatory": "transaction",
    "observed": "activity",
    "control": "transaction",
    "issuer-identity": "identity",
    "issuer_checkpoint": "identity",
    "origin_presence": "activity",
    "documented-presence": "activity",
    "filing-period-presence": "activity",
    "acquisition-date-presence": "activity",
    "asset-transfer-presence": "activity",
    "merger-date-presence": "activity",
    "divestiture-date-presence": "activity",
    "spin-date-presence": "activity",
    "charter": "formation",
    "reported-formation-year": "formation",
    "reincorporation-year": "formation",
    "rename-certificate": "identity",
    "rename-effective": "identity",
    "rename": "identity",
    "listed": "activity",
    "ownership_checkpoint": "activity",
    "antitrust_event": "transaction",
    "industry_metric": "sector",
    "classification": "sector",
}
# Asset and division relations warrant research but do not establish legal succession.
EDGE_KINDS = {
    "acquisition",
    "assets",
    "merger",
    "predecessor",
    "reorganization",
    "spin-off",
    "formation",
    "trust-breakup",
    "trust-distribution",
    "trust-divestiture",
    "divestiture",
    "asset-acquisition",
    "acquisition_assets",
    "control_acquisition",
    "transaction",
    "control",
    "division",
    "spinoff",
    "spin_off",
}
OUTCOMES = {"verified", "source_reported", "conflicting", "no_record", "not_applicable", "lead"}
SOURCE_END = date(2026, 12, 7)
COVERED = {"verified", "source_reported"}


def rows(path):
    stream = gzip.open if path.suffix == ".gz" else Path.open
    with stream(path, "rt", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def read_date(text):
    if not text:
        return ""
    if len(text) == 4:
        return text if 1776 <= int(text) <= SOURCE_END.year else ""
    if len(text) == 8 and text.isdigit():
        text = f"{text[:4]}-{text[4:6]}-{text[6:]}"
    parsed = date.fromisoformat(text + "-01" if len(text) == 7 else text)
    if not date(1776, 1, 1) <= parsed <= SOURCE_END:
        raise ValueError(f"evidence date outside study bounds: {text}")
    return text


class Frontier:
    def __init__(self):
        self.registry = {}
        self.evidence = defaultdict(lambda: defaultdict(list))
        self.predecessors = defaultdict(set)
        self.successors = defaultdict(set)
        self.links = set()

    def node(self, id_, name="", *, family=""):
        if not id_ or ":" not in id_:
            raise ValueError(f"invalid identity {id_}")
        if id_.startswith("cik:") and (len(id_) != 14 or not id_[4:].isdigit()):
            raise ValueError(f"invalid filer identity {id_}")
        node = self.registry.setdefault(
            id_,
            {"id": id_, "name": name or id_, "cik": id_[4:] if id_.startswith("cik:") else "", "roles": set(), "tickers": set()},
        )
        if name and node["name"] == id_:
            node["name"] = name
        if family:
            node["roles"].add(family)
        return node

    def add(self, subject, check, occurred_on, precision, outcome, url, note, related="", kind=""):
        if outcome not in OUTCOMES or check not in CHECKS:
            raise ValueError(f"unrecognized evidence status: {outcome}, {check}")
        if urlsplit(url).scheme != "https" or not urlsplit(url).netloc:
            raise ValueError(f"Non-HTTPS provenance: {url}")
        when = read_date(occurred_on)
        self.node(subject)
        if related:
            self.node(related)
        item = (when, precision, outcome, url, note, related, kind)
        if item not in self.evidence[subject][check]:
            self.evidence[subject][check].append(item)
        # Direction is predecessor/transferor -> successor/controller. No inference of same legal entity.
        if subject != related and related and kind in EDGE_KINDS and outcome == "verified":
            self.predecessors[related].add(subject)
            self.successors[subject].add(related)
            self.links.add((subject, related, when, kind, url))

    def backward(self, id_):
        visited = {id_}
        pending = deque([(id_, 0)])
        while pending:
            current, depth = pending.popleft()
            for other in sorted(self.predecessors[current]):
                if other in visited:
                    continue
                visited.add(other)
                pending.append((other, depth + 1))
                yield other, depth + 1

    def status(self, id_, check):
        statuses = {x[2] for x in self.evidence[id_][check]}
        for status in ("conflicting", "verified", "source_reported", "not_applicable", "no_record", "lead"):
            if status in statuses:
                return status
        return "not_checked"


def seed_sources(study, frontier):
    listing_manifest = json.loads((study / "listings/sources.json").read_text())
    listing_date = listing_manifest["retrieved_utc"][:10]
    aliases = {}
    for r in rows(study / "listings/exchange-associations.csv.gz"):
        id_ = f"cik:{r['cik']}"
        exchange = r["exchange"]
        node = frontier.node(id_, r["sec_name"], family="SEC directory")
        if exchange in {"NYSE", "Nasdaq", "CBOE", "TXSE"}:
            node["roles"].add("SEC national-exchange association")
        node["tickers"].add((exchange, r["ticker"]))
        if r["anchor_company_id"]:
            # The source file's reviewed exact crosswalk is the only authorized alias join.
            alias = r["anchor_company_id"]
            if alias in aliases and aliases[alias] != id_:
                raise ValueError(f"Conflicting exact anchor: {alias}")
            aliases[alias] = id_
        frontier.add(
            id_, "identity", listing_date, "snapshot", "source_reported", listing_manifest["source_url"], "SEC directory CIK/name."
        )
        frontier.add(
            id_,
            "activity",
            listing_date,
            "snapshot",
            "source_reported",
            listing_manifest["source_url"],
            "SEC directory observation, not formation, continuous listing, activity, or security-type proof.",
        )
    for r in rows(study / "clusters/sec-issuer-observations.csv.gz"):
        id_ = f"cik:{r['cik']}"
        frontier.node(id_, r["name"], family="SEC financial sample")
        when = read_date(r["filed"])
        url = r["filing_url"]
        for key, title in (("industry", "sector"), ("revenue_usd", "revenue"), ("net_income_usd", "profit")):
            if r.get(key) and url:
                frontier.add(
                    id_,
                    title,
                    when,
                    "filing-date",
                    "source_reported",
                    url,
                    f"SEC fiscal observation {r['period']}: {r[key]}"
                    + (f" (SIC {r['sic']}; not NAICS)." if key == "industry" else " nominal USD."),
                )
    return aliases


def import_current_seed(study, frontier):
    root = study / "seed"
    roster_path = root / "cik-roster.csv.gz"
    if not roster_path.exists():
        return {}
    manifest = json.loads((root / "manifest.json").read_text())
    for r in rows(roster_path):
        id_ = f"cik:{r['cik']}"
        node = frontier.node(id_, r["sec_name"], family="validated current seed")
        if r["exact_directory_link"] == "True":
            node["roles"].add("exchange symbol corroborated")
        if r["qualifying_periodic_report"] == "True":
            node["roles"].add("recent SEC periodic registrant")
        frontier.add(
            id_,
            "identity",
            "",
            "undated",
            "source_reported",
            "https://www.sec.gov/files/company_tickers_exchange.json",
            "CIK retained in the corroborated exchange or recent periodic-report seed; issuer identity still needs individual verification.",
        )
    for r in rows(root / "exchange-securities.csv.gz"):
        if r["cik"] and r["join_status"].startswith("exact"):
            n = frontier.node("cik:" + r["cik"])
            n["tickers"].add((r["venue"], r["listing_symbol"]))
    for r in rows(root / "periodic-registrants.csv.gz"):
        if r["latest_qualifying_date"] and r["latest_qualifying_index_path"]:
            frontier.add(
                "cik:" + r["cik"],
                "activity",
                r["latest_qualifying_date"],
                "filing-date",
                "verified",
                "https://www.sec.gov/Archives/" + r["latest_qualifying_index_path"],
                "Original qualifying "
                + r["latest_qualifying_form"]
                + " indexed by EDGAR; filing is not proof of current business activity or continued trading.",
            )
    return manifest


def old_evidence(study, frontier, aliases):
    transactions = study / "transactions"
    entity_id = lambda slug: aliases.get(slug, f"entity:{slug}")  # noqa: E731
    for r in rows(transactions / "entities.csv"):
        id_ = entity_id(r["company_id"])
        frontier.node(id_, r["name"], family="named lineage")
        frontier.add(id_, "identity", "", "undated", "verified", r["source_url"], f"Verified named node: {r['name']}.")
    for file in ("historical-entities.csv", "formation-and-breakups.csv", "closure-events.csv"):
        for r in rows(transactions / file):
            id_ = entity_id(r["company_id"])
            event = r["event"]
            frontier.node(id_, r["name"], family="named lineage")
            if file == "closure-events.csv":
                check = "closure"
            elif event.startswith(("formation", "charter", "incorporat", "issuer-formation", "founded")):
                check = "formation"
            else:
                check = "activity"
            when = r["date"][:4] if "year-anchor" in event else r["date"]
            frontier.add(id_, check, when, "year" if len(when) == 4 else "day", "verified", r["source_url"], r["notes"], kind=event)
    for file in ("events.csv", "historical-relationships.csv", "trust-relationships.csv"):
        for r in rows(transactions / file):
            a, b = entity_id(r["source_id"]), entity_id(r["target_id"])
            frontier.add(a, "transaction", r["date"], "day", "verified", r["source_url"], r["notes"], b, r["kind"])
            if a != b and r["kind"] in EDGE_KINDS:
                # Answer the buyer/successor's predecessor question using the same sourced
                # edge, not a second opposite-direction transaction.
                frontier.add(b, "predecessor", r["date"], "day", "verified", r["source_url"], r["notes"], a)
    for r in rows(study / "financials/observations.csv"):
        id_ = entity_id(r["company_id"])
        for value, url, check in (("revenue", "revenue_source", "revenue"), ("profit", "profit_source", "profit")):
            if r[value] and r[url]:
                frontier.add(
                    id_, check, r["as_of"], "filing-date", "verified", r[url], f"{r[value]} {r['currency']}; period end {r['period_end']}."
                )
    for r in rows(study / "financials/quarterly/pe-at-dated-closes.csv"):
        if r["pe_ratio"] and r["status"] == "ttm_known_at_dated_close" and r["source"]:
            frontier.add(
                entity_id(r["company_id"]),
                "pe",
                r["date"],
                "day",
                "verified",
                r["source"],
                f"Dated P/E {r['pe_ratio']}×; TTM disclosed EPS {r['ttm_eps']}.",
            )


def import_manual(study, frontier):
    for path in sorted((study / "lineage").glob("evidence-*.csv")):
        for r in rows(path):
            kind = r["check"]
            check = CHECK_GROUP.get(kind, kind if kind in CHECKS else "transaction")
            if kind not in CHECK_GROUP and kind not in CHECKS and kind not in EDGE_KINDS:
                raise ValueError(f"Unknown research evidence kind {kind!r} in {path.name}")
            subject, related = r["subject_id"], r["related_id"]
            for id_, name_field in ((subject, "subject_name"), (related, "related_name")):
                if id_:
                    frontier.node(id_, r.get(name_field, ""), family="sector research tranche")
            raw_status = r["outcome"]
            if raw_status in OUTCOMES:
                status = raw_status
            elif raw_status.startswith("completed") or raw_status in {
                "documented",
                "filing-confirmed",
                "majority_control",
                "distribution_effective",
                "legal_incorporation",
                "documented_ranch_origin",
                "operating_origin",
                "predecessor_operations",
                "first_mill_groundbreaking",
                "first_steel_mill",
                "company_cofounding",
                "dissolution_denied",
                "co_defendant_in_consent_decree",
                "packers_and_stockyards_act_enacted",
                "ipo_closed",
                "documented_mining_origin",
                "cooperative_conversion_effective",
                "proposed_acquisition_abandoned",
                "subsidiary_not_independent_equity",
            }:
                status = "verified"
            elif raw_status.startswith(("cr4_pct=", "share_family_", "listed_equity", "private_")):
                status = "source_reported"
            else:
                raise ValueError(f"Unknown observed outcome {raw_status!r} in {path.name}")
            note = f"{raw_status}: {r['note']}" if raw_status not in OUTCOMES else r["note"]
            when = r["occurred_on"]
            if r["precision"] in {"year", "month"} and when:
                when = when[: 4 if r["precision"] == "year" else 7]
            frontier.add(subject, check, when, r["precision"], status, r["source_url"], note, related, kind)
            if related and kind in EDGE_KINDS and status == "verified":
                frontier.add(related, "predecessor", when, r["precision"], status, r["source_url"], note, subject)


def export(study, dest):
    f = Frontier()
    aliases = seed_sources(study, f)
    current_seed = import_current_seed(study, f)
    names = study / "lineage/entity-directory.csv"
    if names.exists():
        for r in rows(names):
            f.node(r["id"], r["name"], family="reviewed sector identity")
    old_evidence(study, f, aliases)
    import_manual(study, f)
    statuses = {key: Counter() for key in CHECKS}
    output = []
    for id_, node in sorted(f.registry.items()):
        gate = {q: f.status(id_, q) for q in CHECKS}
        for q, status in gate.items():
            statuses[q][status] += 1
        todo = [q for q, status in gate.items() if status not in COVERED]
        lineage = list(f.backward(id_))
        output.append(
            {
                **node,
                "roles": sorted(node["roles"]),
                "tickers": sorted(node["tickers"]),
                "gates": gate,
                "todo": todo,
                "predecessor_count": len(lineage),
                "ancestors": lineage,
                "successors": sorted(f.successors[id_]),
                "evidence": {
                    key: [
                        {
                            "date": item[0],
                            "precision": item[1],
                            "outcome": item[2],
                            "url": item[3],
                            "note": item[4],
                            "related": item[5],
                            "kind": item[6],
                        }
                        for item in sorted(items, reverse=True)
                    ][: (16 if key in {"formation", "transaction", "predecessor", "closure"} else 3)]
                    for key, items in f.evidence[id_].items()
                    if items
                },
            }
        )
    dest.mkdir(parents=True, exist_ok=True)
    snapshot = {
        "as_of": SOURCE_END.isoformat(),
        "checks": CHECKS,
        "gates": {key: dict(sorted(value.items())) for key, value in statuses.items()},
        "roster": len(output),
        "national_exchange_filers": sum("SEC national-exchange association" in x["roles"] for x in output),
        "individual_filings_sample_filers": sum("SEC financial sample" in x["roles"] for x in output),
        "validated_seed_ciks": sum("validated current seed" in x["roles"] for x in output),
        "corroborated_exchange_ciks": sum("exchange symbol corroborated" in x["roles"] for x in output),
        "recent_periodic_registrant_ciks": sum("recent SEC periodic registrant" in x["roles"] for x in output),
        "fully_documented": sum(not x["todo"] for x in output),
        "nodes_with_documented_predecessors": sum(bool(x["ancestors"]) for x in output),
        "lineage_edges": len(f.links),
        "local_sources": {
            str(p.relative_to(study)): hashlib.sha256(p.read_bytes()).hexdigest()
            for glob in (
                "listings/*.gz",
                "clusters/*.gz",
                "transactions/*.csv",
                "financials/observations.csv",
                "financials/quarterly/pe-at-dated-closes.csv",
                "lineage/evidence-*.csv",
                "lineage/entity-directory.csv",
                "seed/*.csv.gz",
                "seed/manifest.json",
            )
            for p in sorted(study.glob(glob))
        },
    }
    for path, body in (
        (
            "index.json",
            {"summary": snapshot, "companies": output, "sectors": rows(study / "seed/naics-2022-sectors.csv") if current_seed else []},
        ),
        ("sources.json", snapshot),
    ):
        (dest / path).write_text(json.dumps(body, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")
    return snapshot


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study", type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument("--out", type=Path, default=Path(__file__).resolve().parent)
    args = p.parse_args()
    print(json.dumps(export(args.study, args.out), indent=2))


if __name__ == "__main__":
    main()
