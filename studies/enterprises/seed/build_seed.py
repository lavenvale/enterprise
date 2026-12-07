#!/usr/bin/env python3
"""Normalize a dated SEC / exchange seed. Requires lxml and openpyxl."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from lxml import html
from openpyxl import load_workbook

SNAPSHOT = "2026-12-07"
START = "2025-07-01"
QUARTERS = ("2025Q3", "2025Q4", "2026Q1", "2026Q2", "2026Q3", "2026Q4")
SOURCES = {
    "nasdaq": "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqlisted.txt",
    "other": "https://www.nasdaqtrader.com/dynamic/SymDir/otherlisted.txt",
    "sec": "https://www.sec.gov/files/company_tickers_exchange.json",
    "venues": "https://www.sec.gov/about/divisions-offices/division-trading-markets/national-securities-exchanges",
    "naics": "https://www.census.gov/naics/2022NAICS/2-6%20digit_2022_Codes.xlsx",
    "sic": "https://www.sec.gov/search-filings/standard-industrial-classification-sic-code-list",
    "txse": "https://www.txse.com/listings/all-listings",
    "nysetx": "https://www.nyse.com/markets/nyse-texas/listings",
    "nasdaqtx": "https://www.nasdaq.com/nasdaq-texas",
    "ltse": "https://ltse.com/listing",
}
for q in QUARTERS:
    SOURCES[q] = f"https://www.sec.gov/Archives/edgar/full-index/{q[:4]}/QTR{q[-1]}/master.gz"

FORMS = {"10-K", "20-F", "40-F", "1-K", "10-Q"}
STATUS = {"15-12B", "15-12G", "15-15D", "15F-12B", "15F-12G", "15F-15D"}
BDC = {"N-54A", "N-54C", "N-6F"}
FUNDS = {"N-CEN", "N-CSR", "N-CSRS", "N-PORT", "NPORT-P", "N-2", "N-1A"}
CODES = {"A": "XNYS_AMERICAN", "N": "XNYS", "P": "ARCX", "Z": "BZX", "V": "IEXG", "F": "TXSE", "M": "XNYS_TEXAS"}
VENUES = {
    "XNYS_AMERICAN": "NYSE American LLC",
    "XNYS": "New York Stock Exchange LLC",
    "ARCX": "NYSE Arca, Inc.",
    "BZX": "Cboe BZX Exchange, Inc.",
    "IEXG": "Investors Exchange LLC",
    "TXSE": "Texas Stock Exchange LLC",
    "XNYS_TEXAS": "NYSE Texas, Inc.",
    "XNAS": "The Nasdaq Stock Market",
}
MATCH = {"Nasdaq": {"XNAS"}, "NYSE": {"XNYS", "XNYS_AMERICAN", "ARCX", "XNYS_TEXAS"}, "CBOE": {"BZX"}, "TXSE": {"TXSE"}}


def cik(value):
    return f"{int(value):010d}"


def dump(out, name, fields, rows):
    path = out / name
    if path.suffix == ".gz":
        with path.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as f:
            with io.TextIOWrapper(f, encoding="utf8", newline="") as body:
                w = csv.writer(body, lineterminator="\n")
                w.writerow(fields)
                w.writerows(rows)
    else:
        with path.open("w", encoding="utf8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(fields)
            w.writerows(rows)


def quoted_index(inp):
    sec = json.loads((inp / "sec").read_text())
    assert sec["fields"] == ["cik", "name", "ticker", "exchange"]
    by_ticker = defaultdict(set)
    for c, _, sym, ex in sec["data"]:
        by_ticker[sym.upper()].add((cik(c), ex or ""))
    return sec, by_ticker


def securities(inp, by_ticker):
    counts = defaultdict(Counter)
    rows = []
    footers = {}
    for key in ("nasdaq", "other"):
        with (inp / key).open(newline="", encoding="utf-8-sig") as f:
            for d in csv.DictReader(f, delimiter="|"):
                sym = d.get("Symbol") or d.get("ACT Symbol")
                if sym.startswith("File Creation Time:"):
                    footprint = sym.split(": ", 1)[1]
                    footers[key] = datetime.strptime(footprint, "%m%d%Y%H:%M").isoformat()
                    continue
                market = "XNAS" if key == "nasdaq" else CODES.get(d["Exchange"], "unmapped_" + d["Exchange"])
                aliases = {sym, d.get("CQS Symbol"), d.get("NASDAQ Symbol")} - {None, ""}
                cands = {(c, e) for a in aliases for c, e in by_ticker.get(a.upper(), set())}
                agreed = {c for c, e in cands if market in MATCH.get(e, set())}
                status = (
                    "exact_symbol_exchange_compatible"
                    if len(agreed) == 1
                    else (
                        "unlinked_exchange_mismatch"
                        if cands and not agreed
                        else "unlinked_no_unique_CIK"
                        if agreed
                        else "unlinked_no_exact_symbol"
                    )
                )
                linked = next(iter(agreed)) if len(agreed) == 1 else ""
                test, etf = d["Test Issue"] == "Y", d["ETF"] == "Y"
                if test:
                    status, linked = "test_security", ""
                classify = "test" if test else "etf" if etf else "unclassified_non_etf"
                rows.append(
                    (
                        market,
                        sym,
                        d.get("CQS Symbol", ""),
                        d.get("NASDAQ Symbol", sym),
                        d["Security Name"],
                        classify,
                        linked,
                        status,
                        ";".join(sorted({c for c, _ in cands})),
                        key,
                    )
                )
                counts[market][classify] += 1
                if linked:
                    counts[market]["exact_cik_links"] += 1
    assert set(footers) == {"nasdaq", "other"}
    assert len({(r[0], r[1]) for r in rows}) == len(rows)
    return sorted(rows), footers, counts


def venue_tables(inp, counts):
    page = html.parse(str(inp / "venues"))
    result = []
    for node in page.xpath("//p[contains(.,'Following is a list')]/following-sibling::ul[1]/li/a"):
        name = node.text_content().strip()
        code = next((c for c, n in VENUES.items() if name == n), "")
        context = "no machine-readable primary listing evidence in this seed; not a verified zero"
        if code:
            context = "Nasdaq Trader counts below include security types that are not companies"
        if name in {"Nasdaq Texas, LLC", "NYSE Texas, Inc."}:
            context += "; independent dual listing sources exist; dual listing edges not exhaustively enumerated"
        if name == "Texas Stock Exchange LLC":
            context += "; confirmed separate primary listing venue by exchange's October 2026 issuer announcement"
        result.append(
            (
                name,
                node.get("href"),
                code,
                counts[code]["unclassified_non_etf"] if code else "",
                counts[code]["etf"] if code else "",
                counts[code]["test"] if code else "",
                counts[code]["exact_cik_links"] if code else "",
                context,
            )
        )
    assert "Texas Stock Exchange LLC" in {x[0] for x in result}
    return result


def reports(inp):
    filings = defaultdict(dict)
    cover = {}
    for q in QUARTERS:
        f = inp / f"{q}.gz"
        n = 0
        last = ""
        with gzip.open(f, "rt", encoding="latin-1", newline="") as source:
            for line in source:
                if line.startswith("Last Data Received:"):
                    cover[q] = {"sec_header_last_data_received": line.partition(":")[2].strip()}
                if not line[0].isdigit():
                    continue
                cr = line.rstrip("\r\n").split("|")
                if len(cr) != 5 or not cr[0].isdigit():
                    raise ValueError(f"invalid {q} row")
                c, name, form, day, path = cr
                last = max(day, last)
                if not START <= day <= SNAPSHOT:
                    continue
                form = form.removesuffix("/A")
                if form in FORMS | STATUS | BDC | FUNDS:
                    n += 1
                    key = cik(c)
                    item = (day, path, name)
                    if item > filings[key].get(form, ("", "", "")):
                        filings[key][form] = item
        cover.setdefault(q, {})
        cover[q].update(latest_observed_filing_date=last, qualifying_or_context_form_rows=n)
    return filings, cover


def sources(inp):
    result = {}
    for n, url in SOURCES.items():
        p = inp / (n + ".gz" if n in QUARTERS else n)
        d = {"source": url}
        h = inp / (n + ".headers")
        if h.exists():
            text = h.read_text(errors="replace")
            for key in ("date", "last-modified", "etag"):
                vals = re.findall(rf"(?im)^{key}:(.+)$", text)
                if vals:
                    d["http_" + key.replace("-", "_")] = vals[-1].strip()
            status = re.findall(r"(?m)^HTTP/\S+\s+(\d+)", text)
            if status:
                d["http_status"] = int(status[-1])
        if p.exists():
            with p.open("rb") as f:
                d["sha256"] = hashlib.file_digest(f, "sha256").hexdigest()
            d["bytes"] = p.stat().st_size
        result[n] = d
    return result


def run(inp, out):
    out.mkdir(parents=True, exist_ok=True)
    sec, mapping = quoted_index(inp)
    rows, footers, coverage = securities(inp, mapping)
    venues = venue_tables(inp, coverage)
    filings, report_coverage = reports(inp)
    listed = defaultdict(list)
    periodic = []
    for r in rows:
        if r[6]:
            listed[r[6]].append(r)
    for c, d in sorted(filings.items()):
        active = set(d) & FORMS
        if not active:
            continue
        top = max(d[f] + (f,) for f in active)
        remove = max((d[f] + (f,) for f in set(d) & STATUS), default=("", "", "", ""))
        fund = max((d[f] + (f,) for f in set(d) & FUNDS), default=("", "", "", ""))
        bdc = max((d[f] + (f,) for f in set(d) & BDC), default=("", "", "", ""))
        flag = (
            "bdc_election_observed"
            if bdc[3] == "N-54A"
            else "bdc_notice_observed"
            if bdc[3] == "N-6F"
            else "bdc_withdrawal_observed"
            if bdc[3] == "N-54C"
            else "fund_form_observed"
            if fund[0]
            else "not_established"
        )
        periodic.append(
            (
                c,
                top[2],
                top[3],
                top[0],
                top[1],
                ";".join(sorted(active)),
                remove[0],
                remove[3],
                remove[1],
                flag,
                bdc[0],
                bdc[3],
                bdc[1],
                fund[0],
                fund[3],
                fund[1],
                ";".join(sorted({r[0] for r in listed[c]})),
            )
        )
    assert len({r[0] for r in periodic}) == len(periodic)
    active_ciks = {r[0] for r in periodic}
    # Disclose namespace partition rather than treating a ticker as a company.
    issuer_rows = []
    sec_names = {cik(c): n for c, n, _, _ in sec["data"]}
    for c in sorted(set(listed) | active_ciks):
        directory_rows = listed[c]
        if not directory_rows and c not in active_ciks:
            continue
        issuer_rows.append(
            (
                c,
                sec_names.get(c) or next((r[1] for r in periodic if r[0] == c), ""),
                c in active_ciks,
                bool(directory_rows),
                len(directory_rows),
                sum(r[5] == "etf" for r in directory_rows),
                sum(r[5] == "unclassified_non_etf" for r in directory_rows),
                ";".join(sorted({r[0] for r in directory_rows})),
            )
        )
    with (inp / "naics").open("rb") as f:
        wb = load_workbook(f, read_only=True, data_only=True)
        taxonomy = [
            (str(c), t.strip()) for _, c, t, *_ in wb.active.values if isinstance(t, str) and re.fullmatch(r"\d{2,6}(?:-\d{2})?", str(c))
        ]
    sectors = [r for r in taxonomy if re.fullmatch(r"\d{2}(?:-\d{2})?", r[0])]
    assert len(sectors) == 20
    sic = []
    for row in html.parse(str(inp / "sic")).xpath("//table//tr"):
        data = [" ".join(x.text_content().split()) for x in row.xpath("./td")]
        if len(data) == 3 and data[0].isdigit():
            sic.append((data[0].zfill(4), data[1], data[2]))
    dump(
        out,
        "exchange-securities.csv.gz",
        (
            "venue",
            "listing_symbol",
            "cqs_symbol",
            "nasdaq_symbol",
            "security_name",
            "security_class",
            "cik",
            "join_status",
            "candidate_ciks",
            "directory",
        ),
        rows,
    )
    dump(
        out,
        "national-venues.csv",
        ("registered_venue", "official_website", "directory_code", "non_etf_unclassified", "etf", "test", "exact_cik_links", "scope_notes"),
        venues,
    )
    dump(
        out,
        "periodic-registrants.csv.gz",
        (
            "cik",
            "sec_name",
            "latest_qualifying_form",
            "latest_qualifying_date",
            "latest_qualifying_index_path",
            "qualifying_forms",
            "latest_15_date",
            "latest_15_form",
            "latest_15_index_path",
            "fund_or_bdc_evidence",
            "latest_bdc_date",
            "latest_bdc_form",
            "latest_bdc_index_path",
            "latest_fund_date",
            "latest_fund_form",
            "latest_fund_index_path",
            "exchange_venues",
        ),
        periodic,
    )
    dump(
        out,
        "cik-roster.csv.gz",
        (
            "cik",
            "sec_name",
            "qualifying_periodic_report",
            "exact_directory_link",
            "directory_securities",
            "etf_directory_securities",
            "unclassified_non_etf_securities",
            "directory_venues",
        ),
        issuer_rows,
    )
    dump(
        out,
        "naics-2022-sectors.csv",
        ("naics_2022_sector", "title", "seed_issuer_coverage"),
        [(c, t, "not_established") for c, t in sectors],
    )
    dump(out, "naics-2022-structure.csv", ("naics_2022_code", "title"), taxonomy)
    dump(out, "sec-sic.csv", ("sec_sic", "office", "industry_title"), sic)
    totals = {
        "snapshot": SNAPSHOT,
        "periodic_start": START,
        "registered_section_6a_venues": len(venues),
        "non_test_directory_securities": sum(r[5] != "test" for r in rows),
        "test_directory_securities": sum(r[5] == "test" for r in rows),
        "linked_non_test_directory_securities": sum(bool(r[6]) for r in rows),
        "unlinked_non_test_directory_securities": sum(r[5] != "test" and not r[6] for r in rows),
        "unique_exact_link_ciks": sum(bool(v) for v in listed.values()),
        "qualifying_periodic_report_ciks": len(periodic),
        "union_ciks": len(issuer_rows),
        "intersection_ciks": sum(r[2] and r[3] for r in issuer_rows),
        "recent_periodic_fund_or_bdc_flags": dict(Counter(r[9] for r in periodic)),
        "naics_sectors": len(sectors),
        "naics_structure_rows": len(taxonomy),
        "sec_sic_rows": len(sic),
        "directory_creation_time_local_et": footers,
        "directory_counts_by_venue": dict(coverage),
        "quarter_coverage": report_coverage,
        "inputs": sources(inp),
    }
    (out / "manifest.json").write_text(json.dumps(totals, indent=2, sort_keys=True) + "\n")
    print(json.dumps({k: v for k, v in totals.items() if not isinstance(v, dict)}, indent=2))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--out", type=Path, default=Path(__file__).parent)
    a = p.parse_args()
    run(a.input, a.out)
