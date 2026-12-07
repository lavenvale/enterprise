"""Extract one December-2025 10-K observation per SEC registrant."""

import argparse
import csv
import gzip
import hashlib
import io
import json
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
from zipfile import ZipFile

END = "20251231"
QUARTERS = ("2026q1", "2026q2", "2026q3")
FSD_URL = "https://www.sec.gov/files/dera/data/financial-statement-data-sets/{}.zip"
SIC_URL = "https://www.sec.gov/search-filings/standard-industrial-classification-sic-code-list"
REVENUE = (
    "Revenues",
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "SalesRevenueNet",
    "RevenuesNetOfInterestExpense",
)
PROFIT = "NetIncomeLoss"
EXCHANGES = {"Nasdaq", "NYSE", "CBOE", "TXSE"}
FIELDS = (
    "cik",
    "name",
    "sic",
    "industry",
    "sic_prefix",
    "business_country",
    "business_region",
    "incorporation_country",
    "incorporation_region",
    "filed",
    "period",
    "accession",
    "source_quarter",
    "filing_url",
    "exchange_labels",
    "revenue_tag",
    "revenue_usd",
    "net_income_usd",
    "fit_status",
)


class TableRows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.row = None
        self.cell = None
        self.rows = []

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        if tag == "td" and self.row is not None:
            self.cell = []

    def handle_data(self, text):
        if self.cell is not None:
            self.cell.append(text)

    def handle_endtag(self, tag):
        if tag == "td" and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        if tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None


def sic_titles(path):
    parser = TableRows()
    parser.feed(path.read_text(encoding="utf-8"))
    titles = {f"{int(r[0]):04d}": r[2] for r in parser.rows if len(r) == 3 and r[0].isdigit()}
    if len(titles) < 300:
        raise ValueError("SEC SIC table did not parse")
    return titles


def records(bundle, name):
    with bundle.open(name + ".txt") as f:
        yield from csv.DictReader(io.TextIOWrapper(f, encoding="utf-8"), delimiter="\t")


def get_exchanges(path):
    by_cik = defaultdict(set)
    with gzip.open(path, "rt", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["exchange"] in EXCHANGES:
                by_cik[row["cik"]].add(row["exchange"])
    return by_cik


def collect(paths):
    all_filings = defaultdict(list)
    for path in paths:
        with ZipFile(path) as bundle:
            subs = {
                row["adsh"]: row
                for row in records(bundle, "sub")
                if row["form"] == "10-K"
                and row["period"] == END
                and row["fp"] == "FY"
                and "20260101" <= row["filed"] <= "20260930"
                and row["cik"].isdigit()
            }
            faces = {
                (row["adsh"], row["tag"], row["version"])
                for row in records(bundle, "pre")
                if row["adsh"] in subs
                and row["stmt"] == "IS"
                and row["tag"] in (*REVENUE, PROFIT)
                and row["version"].startswith("us-gaap/")
            }
            amounts = defaultdict(lambda: defaultdict(set))
            for row in records(bundle, "num"):
                key = row["adsh"], row["tag"], row["version"]
                if key not in faces or row["ddate"] != END or row["qtrs"] != "4" or row["uom"] != "USD":
                    continue
                if row["segments"] or row["coreg"] or not row["value"]:
                    continue
                try:
                    val = Decimal(row["value"])
                except InvalidOperation:
                    continue
                if val.is_finite():
                    amounts[row["adsh"]][row["tag"]].add(val)
            for adsh, sub in subs.items():
                all_filings[f"{int(sub['cik']):010d}"].append((sub, amounts[adsh], path.stem))
    return all_filings


def select(submissions, sic, exchanges):
    out = []
    for cik, versions in sorted(submissions.items()):
        sub, amounts, quarter = min(versions, key=lambda v: (v[0]["filed"], v[0]["accepted"], v[0]["adsh"]))
        revenue_tag = next((t for t in REVENUE if len(amounts.get(t, ())) == 1), "")
        revenue = next(iter(amounts[revenue_tag])) if revenue_tag else None
        earnings = amounts.get(PROFIT, ())
        profit = next(iter(earnings)) if len(earnings) == 1 else None
        industry = f"{int(sub['sic']):04d}" if sub["sic"].isdigit() else ""
        exchange = "|".join(sorted(exchanges[cik]))
        if not exchange:
            status = "no_current_national_exchange_match"
        elif not industry or industry not in sic:
            status = "unknown_sic"
        elif industry[:2] in {str(i) for i in range(60, 68)}:
            status = "finance_insurance_real_estate"
        elif revenue is None or profit is None:
            status = "missing_or_ambiguous_annual_metrics"
        elif revenue < 1_000_000:
            status = "revenue_below_1m"
        else:
            status = "fit"
        out.append(
            dict(
                cik=cik,
                name=sub["name"],
                sic=industry,
                industry=sic.get(industry, ""),
                sic_prefix=industry[:2],
                business_country=sub["countryba"],
                business_region=sub["stprba"],
                incorporation_country=sub["countryinc"],
                incorporation_region=sub["stprinc"],
                filed=sub["filed"],
                period=sub["period"],
                accession=sub["adsh"],
                source_quarter=quarter,
                filing_url=f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{sub['adsh'].replace('-', '')}/{sub['adsh']}-index.html",
                exchange_labels=exchange,
                revenue_tag=revenue_tag,
                revenue_usd=revenue,
                net_income_usd=profit,
                fit_status=status,
            )
        )
    return out


def sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bulk-dir", type=Path, required=True)
    p.add_argument("--sic-html", type=Path, required=True)
    p.add_argument("--listings", type=Path, required=True)
    p.add_argument("--output", type=Path, default=Path(__file__).resolve().parent)
    a = p.parse_args()
    paths = [a.bulk_dir / (q + ".zip") for q in QUARTERS]
    src = collect(paths)
    out = select(src, sic_titles(a.sic_html), get_exchanges(a.listings))
    a.output.mkdir(parents=True, exist_ok=True)
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(out)
    raw = buf.getvalue().encode("utf-8")
    with (a.output / "sec-issuer-observations.csv.gz").open("wb") as f:
        with gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0) as compressed:
            compressed.write(raw)
    summary = dict(
        scope_period_end=END,
        eligible_10k_filers=len(out),
        distinct_accessions=sum(len(v) for v in src.values()),
        snapshot=revisions(paths, a.sic_html, a.listings),
        normalized_csv_sha256=hashlib.sha256(raw).hexdigest(),
        statuses=dict(sorted(Counter(row["fit_status"] for row in out).items())),
    )
    (a.output / "sources.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary["statuses"], indent=2))


def revisions(paths, sic, listings):
    return dict(
        sec_quarters=[dict(url=FSD_URL.format(p.stem), sha256=sha(p)) for p in paths],
        sic_dictionary=dict(url=SIC_URL, sha256=sha(sic)),
        exchange_associations=dict(
            path="../listings/exchange-associations.csv.gz",
            sha256=sha(listings),
            observed="2026-12-07T16:47:05+00:00",
        ),
    )


if __name__ == "__main__":
    main()
