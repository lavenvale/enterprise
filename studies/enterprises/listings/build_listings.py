"""Normalize SEC EDGAR exchange associations without claiming security classification."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import os
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
URL = "https://www.sec.gov/files/company_tickers_exchange.json"
DOC = "https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data"
ANCHORS = {
    1001039: "disney-legacy",
    1744489: "disney",
    789019: "microsoft",
    34088: "exxonmobil",
    2115436: "exxonmobil-holdings",
    93410: "chevron",
    19617: "jpmorgan-chase",
    1288776: "google",
    1652044: "alphabet",
    1018724: "amazon",
    1326801: "meta",
}
FIELDS = ("cik", "sec_name", "ticker", "exchange", "anchor_company_id")


def normalized(raw):
    src = json.loads(raw)
    if src["fields"] != ["cik", "name", "ticker", "exchange"]:
        raise ValueError(f"Unexpected SEC columns: {src['fields']}")
    keys = {}
    for cik, name, symbol, exchange in src["data"]:
        if not (isinstance(cik, int) and 0 < cik < 10**10 and name and symbol):
            raise ValueError(f"Unexpected SEC record: {(cik, name, symbol, exchange)}")
        key = (cik, exchange or "", symbol)
        if key in keys and keys[key] != name:
            raise ValueError(f"Conflicting SEC names for one SEC exchange association: {key}")
        keys[key] = name
    return [
        dict(
            cik=f"{cik:010d}",
            sec_name=keys[(cik, exchange, symbol)],
            ticker=symbol,
            exchange=exchange,
            anchor_company_id=ANCHORS.get(cik, ""),
        )
        for cik, exchange, symbol in sorted(keys)
    ], len(src["data"])


def build(raw, when, last_modified, out):
    rows, source_rows = normalized(raw)
    out.mkdir(parents=True, exist_ok=True)
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    paper = buffer.getvalue().encode("utf-8")
    with (out / "exchange-associations.csv.gz").open("wb") as target:
        with gzip.GzipFile(filename="", fileobj=target, mode="wb", mtime=0) as encoded:
            encoded.write(paper)
    exchange_associations, exchange_ciks = Counter(), defaultdict(set)
    anchor_links = defaultdict(list)
    symbols = defaultdict(set)
    for row in rows:
        exchange = row["exchange"] or "(not supplied)"
        exchange_associations[exchange] += 1
        exchange_ciks[exchange].add(row["cik"])
        symbols[(exchange, row["ticker"])].add(row["cik"])
        if row["anchor_company_id"]:
            anchor_links[row["anchor_company_id"]].append(dict(ticker=row["ticker"], exchange=row["exchange"] or None))
    snapshot = dict(
        source_url=URL,
        source_documentation=DOC,
        retrieved_utc=when,
        http_last_modified=last_modified or None,
        raw_source_sha256=hashlib.sha256(raw).hexdigest(),
        normalized_csv_sha256=hashlib.sha256(paper).hexdigest(),
        source_rows=source_rows,
        distinct_exchange_symbol_cik_rows=len(rows),
        distinct_ciks=len({r["cik"] for r in rows}),
        ambiguous_exchange_symbol_pairs=sum(len(v) > 1 for v in symbols.values()),
        exchange_counts={
            exchange: dict(associations=values, distinct_ciks=len(exchange_ciks[exchange]))
            for exchange, values in sorted(exchange_associations.items())
        },
        exact_anchor_cik_matches=[
            dict(company_id=id_, cik=f"{cik:010d}", associations=anchor_links.get(id_, []))
            for cik, id_ in sorted(ANCHORS.items(), key=lambda pair: pair[1])
        ],
    )
    (out / "sources.json").write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    return snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--input", type=Path, help="Original cached SEC JSON")
    mode.add_argument("--download", action="store_true", help="Get the current snapshot from SEC")
    parser.add_argument("--retrieved-utc")
    parser.add_argument("--http-last-modified")
    parser.add_argument("--output", type=Path, default=ROOT)
    args = parser.parse_args()
    when, modified = args.retrieved_utc, args.http_last_modified
    if args.input:
        if not when:
            parser.error("--input requires --retrieved-utc from the original retrieval")
        raw = args.input.read_bytes()
    else:
        agent = os.environ.get("SEC_USER_AGENT")
        if not agent:
            parser.error("Set a descriptive SEC_USER_AGENT with your public contact")
        with urlopen(Request(URL, headers={"User-Agent": agent}), timeout=45) as response:
            raw = response.read()
            modified = response.headers.get("Last-Modified")
        when = datetime.now(UTC).isoformat(timespec="seconds")
    datetime.fromisoformat(when)
    meta = build(raw, when, modified, args.output)
    print(f"{meta['distinct_exchange_symbol_cik_rows']} exchange associations; {meta['distinct_ciks']} SEC CIKs")


if __name__ == "__main__":
    main()
