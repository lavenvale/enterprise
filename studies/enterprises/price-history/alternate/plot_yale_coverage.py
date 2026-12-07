"""Plot positive observations by source label; prices remain off-repo."""

import argparse
import csv
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from datetime import date
from tempfile import TemporaryDirectory

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from yale_receipt import verify

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("matrix", type=Path)
parser.add_argument("--image", type=Path, default=Path("yale-monthly-coverage.png"))
args = parser.parse_args()
with TemporaryDirectory() as work:
    normalized = Path(work) / "observations.csv"
    receipt = verify(args.matrix, normalized)
    path = normalized.open(newline="", encoding="utf-8")
    with path:
        counts = Counter((r["month"], r["source_class"]) for r in csv.DictReader(path))

start = 1815 * 12
months = [date(m // 12, m % 12 + 1, 1) for m in range(start, 1926 * 12)]


def series(*labels):
    return [sum(counts[m.strftime("%Y-%m"), label] for label in labels) for m in months]


fig, ax = plt.subplots(figsize=(12, 4.75), facecolor="white")
fig.subplots_adjust(left=0.095, right=0.97, top=0.78, bottom=0.23)
fig.text(0.095, 0.91, "How much of the old New York market is recorded?", fontsize=21, weight="bold", color="#172631")
fig.text(0.095, 0.842, "Old NYSE Project  •  Monthly coverage, 1815–1925", color="#46616d", fontsize=12)
ax.stackplot(
    months,
    series("Equity"),
    series("unlabeled", "NA"),
    series("Debt"),
    colors=["#1d6c72", "#9ac5c4", "#d8933b"],
    linewidth=0,
    labels=["Labeled equity", "Class not recorded", "Labeled debt"],
)
ax.xaxis.set_major_locator(mdates.YearLocator(10))
ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
ax.set(xlim=(months[0], months[-1]), ylim=(0, None), ylabel="Prices recorded per month")
ax.set_axisbelow(True)
ax.grid(axis="y", color="#e6edef", linewidth=0.8)
ax.spines[["right", "top"]].set_visible(False)
ax.spines[["left", "bottom"]].set_color("#bbcbcf")
ax.tick_params(colors="#46616d")
ax.legend(loc="upper left", frameon=False, ncol=3, fontsize=9)
fig.text(0.095, 0.09, "68,850 observed prices across 671 security columns. Missing values were not filled.", fontsize=10, color="#172631")
fig.text(
    0.095,
    0.047,
    "Data made available through the International Center for Finance at Yale University  •  2021 revision",
    fontsize=8.2,
    color="#46616d",
)
fig.savefig(args.image, dpi=144)
