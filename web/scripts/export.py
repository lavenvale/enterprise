"""Export only public enterprise display records; no raw-market archives."""

import argparse
import csv
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zlib
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

REPO = "https://github.com/lavenvale/enterprise"
# The outer reference ring is 0.53 graph units. Allow a small margin for
# its stroke while keeping the radius calibration and the full test reserve.
RING_CENTER_CLEARANCE = 1.14


def read_csv(file):
    with file.open(encoding="utf-8-sig", newline="") as source:
        yield from csv.DictReader(source)


def put(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def reserve_ring_space(nodes):
    """Move only newly conflicting positions; keep the offset of each label."""
    ringed = [node for node in nodes if node["annual"] or node["pe"]]
    ringed.sort(key=lambda node: node["id"])
    plain = [node for node in nodes if not (node["annual"] or node["pe"])]
    offsets = [(math.cos(math.tau * i / 24), math.sin(math.tau * i / 24)) for i in range(24)]
    fixed = []
    for node in ringed:
        x, y = node["x"], node["y"]
        # If our ring fits, leave the source coordinates exactly as published.
        if all(math.hypot(x - n["x"], y - n["y"]) >= RING_CENTER_CLEARANCE for n in fixed):
            fixed.append(node)
            continue
        # Do not introduce new collisions with currently unringed nodes, or
        # displace another ringed node whose original position is already clear.
        others = [n for n in ringed if n is not node]
        nearest_plain = min((math.hypot(x - n["x"], y - n["y"]) for n in plain), default=0.20)
        plain_gap = min(0.20, nearest_plain)
        for step in range(1, 41):
            for dx, dy in offsets:
                dx, dy = dx * step * 0.05, dy * step * 0.05
                if any(math.hypot(x + dx - n["x"], y + dy - n["y"]) < RING_CENTER_CLEARANCE for n in others):
                    continue
                if any(math.hypot(x + dx - n["x"], y + dy - n["y"]) < plain_gap for n in plain):
                    continue
                node.update(x=x + dx, y=y + dy, label_x=node["label_x"] + dx, label_y=node["label_y"] + dy)
                break
            else:
                continue
            break
        else:
            raise ValueError(f"No collision-free financial-ring placement near {node['id']}")
        fixed.append(node)


def export_lineage(study, output):
    builder = study / "lineage/build_index.py"
    if not builder.is_file():
        return
    dest = output / "lineage"
    dest.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([sys.executable, str(builder), "--study", str(study), "--out", tmp], check=True, stdout=subprocess.DEVNULL)
        raw = json.loads((Path(tmp) / "index.json").read_text())
    entries = []
    shards = {}
    for row in raw["companies"]:
        key = row["id"]
        shard = f"records-{zlib.crc32(key.encode()) % 64:02d}"
        entries.append(
            {
                "id": key,
                "name": row["name"],
                "cik": row["cik"],
                "tickers": sorted({ticker for _exchange, ticker in row["tickers"] if ticker}),
                "reviewed": any(label in row["roles"] for label in ("named lineage", "sector research tranche")),
                "shard": shard,
            }
        )
        shards.setdefault(shard, {})[key] = row
    for name, rows in sorted(shards.items()):
        put(dest / (name + ".json"), rows)
    put(dest / "directory.json", {"summary": raw["summary"], "entries": entries, "sectors": raw["sectors"]})


def antitrust_outcomes(path, known, cutoff):
    """Read verified court outcomes, never infer them from case mentions or merger edges."""
    allowed = {"dissolution-order", "consent-decree", "district-court-judgment", "appellate-ruling"}
    if not path.exists():
        return {}
    grouped, seen = {}, set()
    for record in read_csv(path):
        company = record.pop("company_id")
        key = (company, record["case_id"])
        host = urlsplit(record["source_url"])
        decision = date.fromisoformat(record["date"]).isoformat()
        vacated = record.get("vacated_on") or ""
        if (
            company not in known
            or key in seen
            or record["outcome"] not in allowed
            or decision != record["date"]
            or decision > cutoff
            or not record["case"]
            or host.scheme != "https"
            or not host.hostname
            or bool(host.username or host.password)
            or (vacated and (date.fromisoformat(vacated).isoformat() != vacated or not decision < vacated <= cutoff))
        ):
            raise ValueError(f"Invalid antitrust evidence for {key}")
        seen.add(key)
        grouped.setdefault(company, []).append({name: value for name, value in record.items() if value})
    return {company: sorted(records, key=lambda row: (row["date"], row["case_id"])) for company, records in grouped.items()}


def disclosed_market_caps(path, known, cutoff, existing):
    """Read review-mapped direct disclosures without moving their availability dates."""
    seen = {(company, row["market_date"]) for company, series in existing.items() for row in series}
    for row in read_csv(path):
        company = row.pop("company_id")
        key = (company, row["market_date"])
        source = urlsplit(row["market_source"])
        measured = date.fromisoformat(row["market_date"])
        public = date.fromisoformat(row["as_of"])
        if (
            company not in known
            or key in seen
            or measured.isoformat() != row["market_date"]
            or public.isoformat() != row["as_of"]
            or not measured <= public <= date.fromisoformat(cutoff)
            or not re.fullmatch(r"[0-9]{1,10}", row["cik"])
            or not re.fullmatch(r"[A-Z][A-Z0-9.\\-]{0,9}", row["share_symbol"])
            or not re.fullmatch(r"[1-9][0-9]*", row["market_cap"])
            or row["market_basis"] not in {"reported-approximate", "reported-rounded-millions"}
            or source.scheme != "https"
            or source.netloc != "www.sec.gov"
            or not source.path.startswith("/Archives/edgar/data/")
            or source.query or source.fragment
        ):
            raise ValueError(f"Invalid disclosed market capitalization for {key}")
        seen.add(key)
        existing.setdefault(company, []).append(dict(row, currency="USD"))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--study", type=Path, required=True)
    p.add_argument("--revision", required=True)
    p.add_argument("--preview", action="store_true", help="Label working-tree snapshots that may include unstaged evidence")
    p.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "public/data")
    args = p.parse_args()
    if not re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", args.revision):
        p.error("--revision must be the full 40- or 64-character source commit")
    root = args.study
    ns = {"g": "http://graphml.graphdrawing.org/xmlns"}
    tree = ET.parse(root / "enterprises.graphml")
    keys = {e.attrib["id"]: e.attrib["attr.name"] for e in tree.findall("g:key", ns)}

    def fields(n):
        return {keys[e.attrib["key"]]: e.text for e in n.findall("g:data", ns)}

    nodes = []
    for tag in tree.findall(".//g:node", ns):
        f = fields(tag)
        node = {k: f[k] for k in ("name", "state", "state_basis", "source_url") if f.get(k)}
        node.update(id=tag.attrib["id"], x=float(f["x"]), y=float(f["y"]), label_x=float(f["label_x"]), label_y=float(f["label_y"]))
        nodes.append(node)
    edges = []
    for edge in tree.findall(".//g:edge", ns):
        f = fields(edge)
        f.update(source=edge.attrib["source"], target=edge.attrib["target"])
        edges.append(f)
    history = {}
    transactions = root / "transactions"
    for path in [
        transactions / "historical-entities.csv",
        transactions / "formation-and-breakups.csv",
        transactions / "closure-events.csv",
        *sorted((transactions / "sector").glob("*-entities.csv")),
    ]:
        for row in read_csv(path):
            history.setdefault(row["company_id"], []).append({k: row[k] for k in ["date", "event", "source_url", "notes"]})
    annual, market_caps = {}, {}
    for row in read_csv(root / "financials/observations.csv"):
        fields2 = ["as_of", "period_end", "currency", "revenue", "profit", "revenue_source", "profit_source"]
        # Quote rows repeat earlier financial values with quote dates. Only real report
        # observations belong in the fiscal lane, especially as interpolation anchors.
        if not row["market_date"] and (row["revenue"] or row["profit"]):
            annual.setdefault(row["company_id"], []).append({k: row[k] for k in fields2})
        if row["market_cap"] and row["market_date"] and row["market_source"] and row["currency"] == "USD":
            caps = ["market_cap", "market_date", "as_of", "currency", "market_source"]
            market_caps.setdefault(row["company_id"], []).append({k: row[k] for k in caps})
    pe = {}
    for row in read_csv(root / "financials/quarterly/pe-at-dated-closes.csv"):
        if row["status"] == "ttm_known_at_dated_close" and row["pe_ratio"]:
            pe.setdefault(row["company_id"], []).append({k: row[k] for k in ["date", "pe_ratio", "source", "symbol", "ttm_eps"]})
    earnings = {}
    for row in read_csv(root / "financials/quarterly/events.csv"):
        if row["status"] in {"quarterly_earnings_observed_price_not_carried", "annual_not_a_quarter"}:
            earnings.setdefault(row["company_id"], set()).add(row["date"])
    audit = json.loads((root / "graph-audit.json").read_text())
    population = json.loads((root / "population/year-to-date.json").read_text())
    cutoff = audit["as_of"]
    sec = json.loads((root / "sec-filings/inventory.json").read_text())
    wiki = json.loads((root / "price-history/wiki/manifest.json").read_text())
    yale = json.loads((root / "price-history/alternate/yale-receipt.json").read_text())
    coverage = {
        "sec": {"from": sec["first_indexed_filing"], "through": sec["latest_indexed_filing"]},
        "wiki": {"from": wiki["first_date"], "through": wiki["last_date"]},
        "yale": {"from": yale["from_month"], "through": yale["to_month"]},
    }
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", cutoff):
        raise ValueError("Missing ISO cutoff in graph-audit.json")
    disclosed_market_caps(root / "financials/market-cap-disclosures.csv", {node["id"] for node in nodes}, cutoff, market_caps)
    nodes.sort(key=lambda e: e["id"])
    edges.sort(key=lambda e: (e["date"], e["source"], e["target"], e["kind"]))
    outcomes = antitrust_outcomes(transactions / "antitrust-outcomes.csv", {node["id"] for node in nodes}, cutoff)
    for node in nodes:
        i = node["id"]
        node.update(
            antitrust=outcomes.get(i, []),
            history=sorted(history.get(i, []), key=lambda e: e["date"]),
            annual=sorted(annual.get(i, []), key=lambda e: (e["as_of"], e["period_end"])),
            market_caps=sorted(market_caps.get(i, []), key=lambda e: (e["market_date"], e["as_of"])),
            pe=sorted(pe.get(i, []), key=lambda e: e["date"]),
            earnings=sorted(earnings.get(i, [])),
        )
    reserve_ring_space(nodes)
    members = {v["id"] for v in nodes}
    if len(members) != len(nodes) or any(e["date"] > cutoff or not {e["source"], e["target"]} <= members for e in edges):
        raise ValueError("Invalid lineage endpoints or dates")
    if any(e["date"] > cutoff for n in nodes for e in n["history"] + n["pe"]):
        raise ValueError("Observed evidence is newer than the research cutoff")
    args.out.mkdir(parents=True, exist_ok=True)
    put(
        args.out / "archive.json",
        {
            "schema": 1,
            "start": "1776-01-01",
            "cutoff": cutoff,
            "revision": args.revision,
            "coverage": coverage,
            "preview": args.preview,
            "source": f"{REPO}/tree/{args.revision}/studies/enterprises",
            "nodes": nodes,
            "edges": edges,
            "scale": audit["ring_scale_maxima"],
        },
    )
    put(args.out / "enterprise-population.json", population)
    sector_file = root / "sectors/sector-bearings.json"
    if sector_file.exists():
        sector_data = json.loads(sector_file.read_text())
        if sector_data.get("schema") != 1 or not set(sector_data["companies"]) <= members:
            raise ValueError("Sector classification references unknown Enterprise nodes")
        put(args.out / "sector-bearings.json", sector_data)
    export_lineage(root, args.out)
    fonts = args.out.parent / "fonts"
    fonts.mkdir(exist_ok=True)
    for name in ("EBGaramond.ttf", "OFL.txt"):
        shutil.copyfile(root / "fonts" / name, fonts / name)


if __name__ == "__main__":
    main()
