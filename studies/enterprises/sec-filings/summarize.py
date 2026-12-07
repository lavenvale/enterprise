"""Plot annual EDGAR index rows and reconcile the agency's annual count file."""

import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import FuncFormatter

ROOT = Path(__file__).resolve().parent
OFFICIAL = "https://www.sec.gov/files/dera/data/number-edgar-filings-form-type/filings_type_year_0926.csv"
GUIDE = "https://www.sec.gov/data-research/sec-markets-data/number-edgar-filings-form-type"


def load(path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, default=ROOT)
    p.add_argument("--official", required=True, type=Path)
    p.add_argument("--font", type=Path, default=ROOT.parent / "fonts" / "EBGaramond.ttf")
    a = p.parse_args()
    years = load(a.output / "annual.csv")
    official = Counter()
    for row in load(a.official):
        official[int(row["Year"])] += int(row["Count"])
    snapshot = json.loads((a.output / "inventory.json").read_text())
    rows = []
    for row in years:
        y = int(row["filed_year"])
        n = int(row["index_rows"])
        aligned = y < 2026 and y in official
        rows.append(
            dict(
                year=y,
                archive_index_rows=n,
                sec_official_form_count=official.get(y, ""),
                index_minus_official=n - official[y] if aligned else "",
                sec_official_scope="Jan–Sep only" if y == 2026 else "calendar year",
            )
        )
    with (a.output / "official-count-comparison.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (a.output / "official-count-source.json").write_text(
        json.dumps(
            dict(
                csv=OFFICIAL,
                documentation=GUIDE,
                last_period="2026-Q3",
                raw_sha256=hashlib.sha256(a.official.read_bytes()).hexdigest(),
                identical_totals_not_assumed=True,
            ),
            indent=2,
        )
        + "\n"
    )
    font_manager.fontManager.addfont(str(a.font))
    plt.rcParams.update(
        {
            "font.family": "EB Garamond",
            "font.size": 16,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": "#b1bbc1",
            "text.color": "#142a39",
        }
    )
    fig, ax = plt.subplots(figsize=(12.8, 6.7))
    fig.subplots_adjust(left=0.092, right=0.97, top=0.80, bottom=0.22)
    fig.text(0.092, 0.92, "The SEC’s electronic filing archive", fontsize=32, color="#142a39")
    fig.text(0.092, 0.86, "Distinct quarterly index associations grouped by reported filing year", fontsize=17, color="#4a6573")
    x = [int(r["filed_year"]) for r in years]
    values = [int(r["index_rows"]) for r in years]
    ax.bar(x, values, color=["#8799a8" if y == 2026 else "#1b6f7f" if y >= 1995 else "#aec5cc" for y in x], width=0.77)
    ax.tick_params(colors="#142a39")
    ax.set_xticks([1993, 1995, 2000, 2005, 2010, 2015, 2020, 2026])
    ax.set_ylabel("Indexed filing associations", labelpad=10)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v / 1e6:g}M" if v else "0"))
    ax.grid(axis="y", color="#dce4e8", linewidth=0.7)
    ax.set_axisbelow(True)
    fig.text(
        0.092,
        0.095,
        "1993 to mid-1994 is sparse early coverage; the 2026 bar is partial. No counts are extrapolated to later dates.",
        fontsize=13,
        color="#4a6573",
    )
    fig.text(
        0.092,
        0.059,
        f"Latest filing date in archive: {snapshot['latest_indexed_filing']}. Sources: SEC EDGAR master indexes and filing metadata.",
        fontsize=13,
        color="#4a6573",
    )
    fig.savefig(a.output / "edgar-annual.png", dpi=155, facecolor="white")


if __name__ == "__main__":
    main()
