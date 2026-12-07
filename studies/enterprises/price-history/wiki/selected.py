#!/usr/bin/env python3
"""Extract year-end unadjusted closes for a small, labeled WIKI subset."""

import argparse
import csv
import io
from pathlib import Path
from zipfile import ZipFile

from audit_wiki import SCHEMA

SYMBOLS = {"AAPL", "AMZN", "CVX", "DIS", "FB", "GOOGL", "JPM", "MSFT", "XOM"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("--out", type=Path, default=Path(__file__).resolve().with_name("selected-year-end.csv"))
    a = p.parse_args()
    selected = {}
    with ZipFile(a.archive) as archive, archive.open("WIKI_PRICES.csv") as raw:
        file = io.TextIOWrapper(raw, encoding="utf-8", newline="")
        if next(csv.reader([next(file)])) != SCHEMA:
            raise ValueError("unexpected header")
        # The fields parsed from relevant records are validated by the CSV parser.
        for line in file:
            ticker = line.partition(",")[0]
            if ticker not in SYMBOLS:
                continue
            row = next(csv.reader([line]))
            day, close = row[1], row[5]
            if not close or not 0 < float(close) < float("inf"):
                continue
            key = (ticker, day[:4])
            previous = selected.get(key)
            if previous is None or previous[0] < day:
                selected[key] = (day, close)
            elif previous[0] == day and close != previous[1]:
                raise ValueError(f"inconsistent same-day close for {ticker} {day}")
    with a.out.open("w", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(("wiki_ticker", "calendar_year", "last_observed_date", "unadjusted_close_usd", "partial_2018"))
        for (ticker, year), (day, close) in sorted(selected.items()):
            writer.writerow((ticker, year, day, close, str(year == "2018").lower()))


if __name__ == "__main__":
    main()
