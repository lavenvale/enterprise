"""Build dated annual presence counts from pinned price, exchange and filing archives."""

import argparse
import calendar
import csv
import gzip
import hashlib
import io
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from zipfile import ZipFile

FORMS = {"10-K", "10-KSB", "10-K405", "10-KT", "10-Q", "10-QSB", "10-QT", "20-F", "40-F"}


def add(result, occurrence, ident):
    year = int(occurrence[:4])
    if occurrence < result[year].get(ident, "9999"):
        result[year][ident] = occurrence


def counts(rows):
    return {year: dict(sorted(Counter(entities.values()).items())) for year, entities in sorted(rows.items())}


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build(root, wiki, yale, edgar):
    wiki_receipt = json.loads((root / "price-history/wiki/manifest.json").read_text())
    if sha(wiki) != wiki_receipt["archive_sha256"]:
        raise ValueError("WIKI archive differs from the acquired copy")
    wiki_rows = defaultdict(dict)
    with ZipFile(wiki) as archive, archive.open("WIKI_PRICES.csv") as member:
        for row in csv.reader(io.TextIOWrapper(member, encoding="utf-8", newline="")):
            if row[5] and row[0] != "ticker" and float(row[5]) > 0:
                add(wiki_rows, row[1], row[0])
    if len({ticker for labels in wiki_rows.values() for ticker in labels}) != 3199:
        raise ValueError("Unexpected WIKI ticker coverage")

    yale_sha = "6abd5ff91733fb607c6fde687e127cb19b1991675c72759b2fe25a64b2294aeb"
    if sha(yale) != yale_sha:
        raise ValueError("Old NYSE CSV differs from the acquired copy")
    yale_rows = defaultdict(dict)
    with yale.open(encoding="utf-8-sig", newline="") as stream:
        lines = csv.reader(stream)
        ids = next(lines)[1:]
        for _ in range(5):
            next(lines)
        for i, (label, *prices) in enumerate(lines):
            y, m = divmod(1815 * 12 + i, 12)
            m += 1
            month, year = label.split("-")
            if month != calendar.month_abbr[m] or int(year) != (y if len(year) == 4 else y % 100):
                raise ValueError(f"Unexpected Yale month: {label}")
            when = date(y, m, calendar.monthrange(y, m)[1]).isoformat()
            for k, value in zip(ids, prices, strict=True):
                if value.strip().upper() not in {"", "NA", "N/A", "."}:
                    try:
                        positive = float(value.replace(",", "")) > 0
                    except ValueError:
                        positive = False
                    if positive:
                        add(yale_rows, when, k)

    sec_rows = defaultdict(dict)
    receipts = {}
    files = sorted(edgar.glob("????-Q?.gz"))
    if [p.stem for p in files] != [f"{y}-Q{q}" for y in range(1993, 2027) for q in range(1, 5)]:
        raise ValueError("Need all 136 1993–2026 EDGAR quarterly index snapshots")
    for p in files:
        receipts[p.name] = sha(p)
        with gzip.open(p, "rt", encoding="latin-1") as stream:
            for line in stream:
                fields = line.strip().split("|")
                if len(fields) == 5 and fields[0].isdigit() and fields[2] in FORMS:
                    when = date.fromisoformat(fields[3])
                    if when.isoformat() <= "2026-12-07":
                        add(sec_rows, when.isoformat(), int(fields[0]))
    return {
        "first_observations_per_day": {"yale": counts(yale_rows), "wiki": counts(wiki_rows), "sec": counts(sec_rows)},
        "acquired_input_sha256": {"wiki": wiki_receipt["archive_sha256"], "yale": yale_sha, "sec": receipts},
        "sec_forms": sorted(FORMS),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--wiki", type=Path, required=True)
    p.add_argument("--yale", type=Path, required=True)
    p.add_argument("--edgar", type=Path, required=True)
    a = p.parse_args()
    here = Path(__file__).resolve().parent
    result = build(here.parent, a.wiki, a.yale, a.edgar)
    (here / "year-to-date.json").write_text(json.dumps(result, separators=(",", ":")) + "\n")
    for source, years in result["first_observations_per_day"].items():
        yearly = {y: sum(days.values()) for y, days in years.items()}
        print(source, len(yearly), max(yearly.items(), key=lambda row: row[1]), list(yearly.items())[-1])


if __name__ == "__main__":
    main()
