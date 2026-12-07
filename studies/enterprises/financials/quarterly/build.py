"""Point-in-time quarterly diluted EPS and P/E snapshots; no historical quote reuse."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CUTOFF = "2026-12-07"
START = "2023-01-01"
ISSUERS = {
    "alphabet": (1652044, "GOOGL", "consolidated_not_verified_class_a", START, CUTOFF),
    "amazon": (1018724, "AMZN", "listed_common_post_2022_split", START, CUTOFF),
    "chevron": (93410, "CVX", "listed_common", START, CUTOFF),
    "disney": (1744489, "DIS", "listed_common", START, CUTOFF),
    "exxonmobil": (34088, "XOM", "listed_common_legacy_cik", START, "2026-06-30"),
    "exxonmobil-holdings": (2115436, "XOM", "listed_common_successor_cik", "2026-07-01", CUTOFF),
    "jpmorgan-chase": (19617, "JPM", "listed_common", START, CUTOFF),
    "meta": (1326801, "META", "common_same_per_share_class_a_and_b", START, CUTOFF),
    "microsoft": (789019, "MSFT", "listed_common", START, CUTOFF),
}
EPS_FIELDS = (
    "company_id",
    "period_start",
    "period_end",
    "published",
    "fiscal_period",
    "eps",
    "basis",
    "event_type",
    "source",
    "accession",
    "detail",
)
QUOTE_FIELDS = (
    "company_id",
    "date",
    "symbol",
    "close",
    "source",
    "basis",
    "ttm_eps",
    "pe_ratio",
    "latest_period_end",
    "period_ends",
    "component_sources",
    "status",
    "same_day_timing_source",
)
EVENT_FIELDS = ("date", "company_id", "event_type", "source", "period_end", "status", "market_date", "market_close", "ttm_eps", "pe_ratio")


def read(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def days(a, b):
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def filing(cik, accn):
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{accn.replace('-', '')}/{accn}-index.html"


def refresh(directory):
    obs, annual, checks = [], [], {}
    for issuer, (cik, symbol, basis, lo, hi) in ISSUERS.items():
        p = directory / f"CIK{cik:010d}.json"
        checks[issuer] = {"url": f"https://data.sec.gov/api/xbrl/companyfacts/{p.name}", "sha256": sha(p)}
        raw = json.loads(p.read_text())
        for f in raw.get("facts", {}).get("us-gaap", {}).get("EarningsPerShareDiluted", {}).get("units", {}).get("USD/shares", []):
            if not {"start", "end", "filed", "accn", "val"} <= f.keys():
                continue
            a, b, t = f["start"], f["end"], f["filed"]
            # Keep only contemporaneous issuer-period tables, not stale comparative restatements.
            if not lo <= b <= t <= hi or a < START:
                continue
            length = days(a, b) + 1
            lag = days(b, t)
            if f["form"] == "10-K" and 350 <= length <= 380 and lag <= 120:
                annual.append(
                    dict(
                        date=t,
                        company_id=issuer,
                        event_type="10-K annual filing",
                        source=filing(cik, f["accn"]),
                        period_end=b,
                        status="annual_not_a_quarter",
                    )
                )
            if f["form"] != "10-Q" or f.get("fp") not in ("Q1", "Q2", "Q3") or not 77 <= length <= 105 or lag > 75:
                continue
            eps = Decimal(str(f["val"]))
            if not eps.is_finite():
                continue
            obs.append(
                dict(
                    company_id=issuer,
                    period_start=a,
                    period_end=b,
                    published=t,
                    fiscal_period=f["fp"],
                    eps=str(eps),
                    basis=basis,
                    event_type="10-Q",
                    source=filing(cik, f["accn"]),
                    accession=f["accn"],
                    detail="Contemporaneous standalone GAAP diluted EPS, SEC Companyfacts USD/shares",
                )
            )

    def unique(rows, fields):
        return [dict(zip(fields, row)) for row in sorted(set(tuple(r.get(k, "") for k in fields) for r in rows))]

    write(ROOT / "sec-quarterly-eps.csv", unique(obs, EPS_FIELDS), EPS_FIELDS)
    write(ROOT / "annual-filing-events.csv", unique(annual, EVENT_FIELDS), EVENT_FIELDS)
    (ROOT / "sources.json").write_text(
        json.dumps(
            {
                "cutoff": CUTOFF,
                "facts": checks,
                "manual_direct_releases_sha256": sha(ROOT / "direct-releases.csv"),
                "same_day_timing_evidence_sha256": sha(ROOT / "same-day-evidence.csv"),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def all_eps():
    obs = read(ROOT / "sec-quarterly-eps.csv")
    for r in read(ROOT / "direct-releases.csv"):
        issuer = r["company_id"]
        _, _, basis, lo, hi = ISSUERS[issuer]
        assert lo <= r["period_end"] <= r["published"] <= hi
        assert 77 <= days(r["period_start"], r["period_end"]) + 1 <= 105
        assert r["source"].startswith("https://") and Decimal(r["eps"]).is_finite()
        obs.append(dict(r, basis=basis, event_type="direct release", accession=""))
    return sorted(obs, key=lambda r: (r["company_id"], r["published"], r["period_end"], r["event_type"], r["source"]))


def window(rows, when, verified_preclose_periods=()):
    def known_before_close(r):
        return r["published"] < when or (
            r["published"] == when and r["period_end"] in verified_preclose_periods and r["event_type"] == "direct release"
        )

    available = defaultdict(list)
    for r in rows:
        if r["published"] <= when:
            available[r["period_end"]].append(r)
    if not available:
        return [], "no_eps_available"
    newest = max(available)
    # Refuse a same-day disclosure without an independently verified release/price timestamp order.
    if not any(known_before_close(r) for r in available[newest]):
        return [], "same_day_disclosure_order_unverified"
    window = []
    for b in sorted(available)[-4:]:
        candidates = [r for r in available[b] if known_before_close(r)]
        if not candidates:
            return [], "same_day_disclosure_order_unverified"
        values = {(r["period_start"], Decimal(r["eps"]), r["basis"]) for r in candidates}
        if len(values) != 1:
            return [], "conflicting_eps_facts"
        window.append(min(candidates, key=lambda r: (r["published"], r["source"])))
    if len(window) != 4:
        return window, "fewer_than_four_disclosed_quarters"
    if any(days(a["period_end"], b["period_start"]) != 1 for a, b in zip(window, window[1:])):
        return window, "nonconsecutive_quarters"
    if not 350 <= days(window[0]["period_start"], window[-1]["period_end"]) + 1 <= 380:
        return window, "unsupported_trailing_period_length"
    if days(window[-1]["period_end"], when) > 155:
        return window, "trailing_window_stale_or_next_release_unverified"
    if len({r["basis"] for r in window}) != 1 or "not_verified" in window[0]["basis"]:
        return window, "class_or_split_basis_unverified"
    return window, "eligible"


def replay(quote_path):
    obs = all_eps()
    write(ROOT / "quarterly-eps.csv", obs, EPS_FIELDS)
    groups = defaultdict(list)
    events = read(ROOT / "annual-filing-events.csv")
    for r in obs:
        groups[r["company_id"]].append(r)
        events.append(
            dict(
                date=r["published"],
                company_id=r["company_id"],
                event_type=r["event_type"],
                source=r["source"],
                period_end=r["period_end"],
                status="quarterly_earnings_observed_price_not_carried",
            )
        )
    prices = []
    timing = {}
    for r in read(ROOT / "same-day-evidence.csv"):
        assert r["timing_source"].startswith("https://www.sec.gov/Archives/")
        assert "00:00:00" <= r["release_time_et"] < "09:30:00"
        k = (r["company_id"], r["market_date"])
        assert k not in timing
        timing[k] = r
    for q in sorted(read(quote_path), key=lambda r: (r["market_date"], r["company_id"])):
        co, t = q["company_id"], q["market_date"]
        _, symbol, basis, lo, hi = ISSUERS[co]
        assert q["symbol"] == symbol and lo <= t <= hi and q["market_source"].startswith("https://www.sec.gov/")
        v = Decimal(q["close"])
        assert v.is_finite() and v > 0
        evidence = timing.get((co, t), {})
        parts, status = window(groups[co], t, (evidence["period_end"],) if evidence else ())
        e = None
        pe = ""
        if status == "eligible":
            e = sum(Decimal(r["eps"]) for r in parts)
            if e > 0:
                pe = str(round(v / e, 6))
                status = "ttm_known_at_dated_close"
            else:
                status = "nonpositive_ttm_eps"
        row = dict(
            company_id=co,
            date=t,
            symbol=symbol,
            close=q["close"],
            source=q["market_source"],
            basis=basis,
            ttm_eps="" if e is None else str(e),
            pe_ratio=pe,
            latest_period_end=parts[-1]["period_end"] if parts else "",
            period_ends=";".join(r["period_end"] for r in parts),
            component_sources=";".join(r["source"] for r in parts),
            status=status,
            same_day_timing_source=evidence.get("timing_source", ""),
        )
        prices.append(row)
        events.append(
            dict(
                date=t,
                company_id=co,
                event_type="documented market close",
                source=q["market_source"],
                period_end=row["latest_period_end"],
                status=status,
                market_date=t,
                market_close=q["close"],
                ttm_eps=row["ttm_eps"],
                pe_ratio=pe,
            )
        )
    write(ROOT / "pe-at-dated-closes.csv", prices, QUOTE_FIELDS)
    write(ROOT / "events.csv", sorted(events, key=lambda r: (r["date"], r["company_id"], r["event_type"], r["source"])), EVENT_FIELDS)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--facts-dir", type=Path, help="Refresh pinned 10-Q/10-K observations from local SEC Companyfacts JSON")
    p.add_argument("--quotes", type=Path, default=ROOT.parent / "quoted-closes.csv")
    a = p.parse_args()
    if a.facts_dir:
        refresh(a.facts_dir)
    replay(a.quotes)


if __name__ == "__main__":
    main()
