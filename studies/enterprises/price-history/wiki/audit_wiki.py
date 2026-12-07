#!/usr/bin/env python3
"""Download and/or audit a frozen WIKI/PRICES archive without publishing prices."""

import argparse
import csv
import hashlib
import io
import json
import shutil
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from urllib.request import urlopen
from zipfile import ZipFile

SOURCE = "https://www.kaggle.com/datasets/marketneutral/quandl-wiki-prices-us-equites"
DOWNLOAD = "https://www.kaggle.com/api/v1/datasets/download/marketneutral/quandl-wiki-prices-us-equites"
METADATA = "https://www.kaggle.com/api/v1/datasets/metadata/marketneutral/quandl-wiki-prices-us-equites"
SCHEMA = ("ticker,date,open,high,low,close,volume,ex-dividend,split_ratio,adj_open,adj_high,adj_low,adj_close,adj_volume").split(",")
EXPECTED_SHA256 = "adfd226694c6f3ec2c56b585d973764180a39a3ec516601721e90096dc1de94f"


def audit(path, out, allow_different=False):
    with path.open("rb") as archive:
        digest = hashlib.file_digest(archive, "sha256").hexdigest()
    if not allow_different and digest != EXPECTED_SHA256:
        raise ValueError(f"Different archive checksum: {digest}")
    count = distinct = duplicates = blank_close = nonpositive = 0
    first = last = None
    ticker_dates_by_year = defaultdict(dict)
    annual_records = Counter()
    dates = {}
    with ZipFile(path) as archive:
        if archive.namelist() != ["WIKI_PRICES.csv"]:
            raise ValueError(f"Unexpected archive contents: {archive.namelist()}")
        size_csv = archive.getinfo("WIKI_PRICES.csv").file_size
        with archive.open("WIKI_PRICES.csv") as raw:
            reader = csv.reader(io.TextIOWrapper(raw, encoding="utf-8", newline=""))
            if next(reader) != SCHEMA:
                raise ValueError("Unexpected CSV schema")
            for row in reader:
                if len(row) != len(SCHEMA) or not row[0]:
                    raise ValueError(f"Malformed key/schema at line {reader.line_num}")
                ticker, day = row[:2]
                key = dates.get(day)
                if key is None:
                    when = date.fromisoformat(day)
                    key = dates[day] = (when.year, 1 << (when - date(when.year, 1, 1)).days)
                year, mask = key
                curr = ticker_dates_by_year[year]
                previous = curr.get(ticker, 0)
                if previous & mask:
                    duplicates += 1
                else:
                    distinct += 1
                    curr[ticker] = previous | mask
                close = row[5]
                if not close:
                    blank_close += 1
                elif not (0 < float(close) < float("inf")):
                    nonpositive += 1
                count += 1
                annual_records[year] += 1
                first = day if first is None or day < first else first
                last = day if last is None or day > last else last
    out.mkdir(parents=True, exist_ok=True)
    tickers = set().union(*(set(x) for x in ticker_dates_by_year.values()))
    summary = dict(
        source=SOURCE,
        download_public_endpoint=DOWNLOAD,
        source_metadata_endpoint=METADATA,
        mirror_license_metadata="unknown",
        publisher_license_archive="https://web.archive.org/web/20150411011214/https://www.quandl.com/data/WIKI",
        publisher_license_statement="original WIKI product public domain, commercial/noncommercial reuse and redistribution",
        mirror_byte_lineage_authenticated=False,
        raw_archive_published=False,
        dataset_upstream="Quandl / Nasdaq Data Link WIKI/PRICES frozen feed",
        archive_sha256=digest,
        archive_bytes=path.stat().st_size,
        csv_uncompressed_bytes=size_csv,
        rows=count,
        distinct_ticker_dates=distinct,
        repeated_ticker_dates=duplicates,
        distinct_ticker_labels=len(tickers),
        distinct_dates=len(dates),
        first_date=first,
        last_date=last,
        blank_unadjusted_close_rows=blank_close,
        invalid_or_nonpositive_unadjusted_close_rows=nonpositive,
        columns=SCHEMA,
        unit="snapshot ticker labels; not necessarily unique issuers or stock classes over time",
    )
    with (out / "annual-coverage.csv").open("w", newline="") as f:
        rows = csv.writer(f, lineterminator="\n")
        rows.writerow(("year", "csv_rows", "distinct_ticker_dates", "distinct_ticker_labels", "distinct_dates"))
        year_days = Counter(v[0] for v in dates.values())
        for year, groups in sorted(ticker_dates_by_year.items()):
            rows.writerow((year, annual_records[year], sum(v.bit_count() for v in groups.values()), len(groups), year_days[year]))
    (out / "manifest.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="raw ZIP storage outside Git")
    parser.add_argument("--download", action="store_true", help="Download without credentials; about 463 MB")
    parser.add_argument("--allow-different-archive", action="store_true")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent)
    a = parser.parse_args()
    if a.download:
        if a.archive.exists():
            parser.error("archive exists; omit --download to audit it")
        a.archive.parent.mkdir(parents=True, exist_ok=True)
        partial = a.archive.with_suffix(a.archive.suffix + ".part")
        with urlopen(DOWNLOAD, timeout=90) as response, partial.open("xb") as target:
            shutil.copyfileobj(response, target, length=1 << 20)
        partial.rename(a.archive)
    audit(a.archive, a.out, a.allow_different_archive)


if __name__ == "__main__":
    main()
