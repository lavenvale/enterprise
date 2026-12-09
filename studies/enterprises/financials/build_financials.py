"""Build date-gated enterprise financial observations from SEC 10-K XBRL."""

import argparse
import csv
import hashlib
import json
import os
import time
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
CUTOFF = "2026-12-07"
ISSUERS = {
    "alphabet": (1652044, "2015-10-02", None),
    "amazon": (1018724, None, None),
    "chevron": (93410, None, None),
    "diamondback-energy": (1539838, "2013-01-01", None),
    "disney": (1744489, "2019-03-20", None),
    "disney-legacy": (1001039, None, "2019-03-20"),
    "exxonmobil": (34088, None, "2026-07-01"),
    "exxonmobil-holdings": (2115436, "2026-07-01", None),
    "google": (1288776, None, "2015-10-02"),
    "jpmorgan-chase": (19617, None, None),
    "marathon-oil": (101778, "2012-01-01", "2024-11-22"),
    "marathon-petroleum": (1510295, "2012-01-01", None),
    "meta": (1326801, None, None),
    "microsoft": (789019, None, None),
    "phillips-66": (1534701, "2013-01-01", None),
    "united-states-steel": (1163302, "2002-01-01", "2025-06-18"),
}
# Start at the first full standalone operating year, not the partial spin-off year.
FULL_PERIOD_START = {
    "diamondback-energy": "2013-01-01",
    "marathon-oil": "2012-01-01",
    "marathon-petroleum": "2012-01-01",
    "phillips-66": "2013-01-01",
    "united-states-steel": "2002-01-01",
}
REVENUES = (
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
)
BANK_REVENUE = ("RevenuesNetOfInterestExpense", "Revenues")
PROFITS = ("NetIncomeLoss", "ProfitLoss")
FIELDS = (
    "company_id",
    "period_end",
    "as_of",
    "currency",
    "revenue",
    "profit",
    "market_cap",
    "pe_ratio",
    "revenue_source",
    "profit_source",
    "market_source",
    "notes",
    "period_start",
    "annual_diluted_eps",
    "eps_source",
    "market_date",
    "share_symbol",
    "market_close",
    "revenue_tag",
    "profit_tag",
)
API = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010}.json"


def filing_url(cik, accession):
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}/{accession}-index.html"


def annual_facts(gaap, tags, unit, lower, upper):
    result = defaultdict(list)
    for priority, tag in enumerate(tags):
        for fact in gaap.get(tag, {}).get("units", {}).get(unit, []):
            start, end, filed = (fact.get(k) for k in ("start", "end", "filed"))
            if fact.get("form") not in {"10-K", "10-K/A"} or not start or not end or not filed:
                continue
            length = (date.fromisoformat(end) - date.fromisoformat(start)).days + 1
            if not 350 <= length <= 380 or not end <= filed <= CUTOFF:
                continue
            if lower and (end < lower or filed < lower):
                continue
            if upper and (end >= upper or filed >= upper):
                continue
            result[(start, end)].append((priority, tag, fact))
    return result


def fact_at(candidates, when):
    candidates = [c for c in candidates if c[2]["filed"] <= when]
    if not candidates:
        return None
    # First available filing date is frozen; prefer documented tag order only within it.
    return min(candidates, key=lambda c: (c[2]["filed"], c[0], c[2]["accn"]))


def normalize(cik, company, data, lower, upper):
    gaap = data["facts"]["us-gaap"]
    rev_tags = BANK_REVENUE if company == "jpmorgan-chase" else REVENUES
    if company in {"chevron", "exxonmobil"}:
        rev_tags = ("Revenues",) + REVENUES
    revs = annual_facts(gaap, rev_tags, "USD", lower, upper)
    incs = annual_facts(gaap, PROFITS, "USD", lower, upper)
    eps = annual_facts(gaap, ("EarningsPerShareDiluted",), "USD/shares", lower, upper)
    by_end = {}
    for start, end in sorted(set(revs) | set(incs)):
        if start < FULL_PERIOD_START.get(company, ""):
            continue
        f_rev = fact_at(revs.get((start, end), ()), CUTOFF)
        f_inc = fact_at(incs.get((start, end), ()), CUTOFF)
        when = max(c[2]["filed"] for c in (f_rev, f_inc) if c)
        f_eps = fact_at(eps.get((start, end), ()), when)
        row = dict(company_id=company, period_start=start, period_end=end, as_of=when, currency="USD")
        row["notes"] = (
            "Reported net revenue (bank), not gross interest inflows."
            if company == "jpmorgan-chase"
            else "SEC annual disclosure; metric tags shown; values are nominal."
        )
        for name, fact in (("revenue", f_rev), ("profit", f_inc), ("annual_diluted_eps", f_eps)):
            if not fact:
                continue
            _, tag, raw = fact
            row[name] = raw["val"]
            row[("eps" if name == "annual_diluted_eps" else name) + "_source"] = filing_url(cik, raw["accn"])
            if name != "annual_diluted_eps":
                row[name + "_tag"] = tag
        old = by_end.get(end)

        # Prefer genuinely paired metrics and first availability. Reject synthetic quartile joins.
        def key(r):
            return ("revenue" not in r or "profit" not in r, r["as_of"], r["period_start"])

        if old is None or key(row) < key(old):
            by_end[end] = row
    return list(by_end.values())


def quote_rows(annual, quote_path):
    by_company = defaultdict(list)
    for row in annual:
        by_company[row["company_id"]].append(row)
    seen = set()
    with quote_path.open(newline="", encoding="utf-8") as handle:
        for quote in csv.DictReader(handle):
            company, when = quote["company_id"], quote["market_date"]
            assert date.fromisoformat(when).isoformat() == when <= CUTOFF
            token = (company, when)
            if token in seen:
                raise ValueError(f"duplicate close on {token}")
            seen.add(token)
            available = [x for x in by_company[company] if x["as_of"] < when]
            if not available:
                continue
            match = max(available, key=lambda x: (x["period_end"], x["as_of"]))
            close, eps = Decimal(quote["close"]), Decimal(str(match.get("annual_diluted_eps", 0)))
            if not close.is_finite() or close <= 0 or not quote["market_source"].startswith("https://www.sec.gov/"):
                raise ValueError(f"invalid close/source on {token}")
            row = dict(
                match, as_of=when, market_date=when, share_symbol=quote["symbol"], market_close=close, market_source=quote["market_source"]
            )
            row["notes"] += " Dated share close / last then-available audited annual diluted EPS; not intrayear TTM."
            if eps > 0:
                row["pe_ratio"] = round(close / eps, 6)
            else:
                row["notes"] += " No multiple for missing or nonpositive annual EPS."
            yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--facts-dir", required=True, type=Path, help="Cache of original SEC CIK##########.json files")
    parser.add_argument("--download", action="store_true", help="Fetch missing cache files from data.sec.gov")
    parser.add_argument("--output", type=Path, default=ROOT / "observations.csv")
    parser.add_argument("--manifest", type=Path, default=ROOT / "sources.json")
    args = parser.parse_args()
    if args.download:
        user_agent = os.environ.get("SEC_USER_AGENT")
        if not user_agent:
            parser.error("--download requires a descriptive SEC_USER_AGENT with your contact")
        args.facts_dir.mkdir(parents=True, exist_ok=True)
    manifest, records = [], []
    for company, (cik, lower, upper) in sorted(ISSUERS.items()):
        url = API.format(cik=cik)
        path = args.facts_dir / url.rsplit("/", 1)[-1]
        if not path.exists():
            if not args.download:
                parser.error(f"missing {path}")
            with urlopen(Request(url, headers={"User-Agent": user_agent, "Accept": "application/json"}), timeout=45) as source:
                data = source.read()
            path.write_bytes(data)
            time.sleep(0.2)
        data = path.read_bytes()
        normalized = normalize(cik, company, json.loads(data), lower, upper)
        manifest.append(dict(company_id=company, cik=cik, url=url, sha256=hashlib.sha256(data).hexdigest(), observations=len(normalized)))
        records.extend(normalized)
    records.extend(quote_rows(records, ROOT / "quoted-closes.csv"))
    records.sort(key=lambda x: (x["company_id"], x["as_of"], x["period_end"], bool(x.get("market_date"))))
    with args.output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    args.manifest.write_text(json.dumps(dict(cutoff=CUTOFF, observations=len(records), inputs=manifest), indent=2) + "\n")
    print(len(records), "observations")


if __name__ == "__main__":
    main()

