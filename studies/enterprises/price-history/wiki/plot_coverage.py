"""Plot audited WIKI archive coverage without extrapolating the feed."""

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import font_manager
from matplotlib import pyplot as plt

root = Path(__file__).resolve().parent
font = root.parents[1] / "fonts/EBGaramond.ttf"
font_manager.fontManager.addfont(font)
plt.rcParams.update({"font.family": font_manager.FontProperties(fname=font).get_name()})
with (root / "annual-coverage.csv").open(newline="") as stream:
    rows = list(csv.DictReader(stream))
fig, axes = plt.subplots(2, 1, figsize=(10.6, 5.6), sharex=True, facecolor="white", layout="constrained")
years = [int(row["year"]) for row in rows]
for ax, field, label in zip(axes, ("distinct_ticker_dates", "distinct_ticker_labels"), ("Unique ticker–days", "Distinct ticker labels")):
    values = [int(row[field]) for row in rows]
    ax.bar(years[:-1], values[:-1], color="#466678", width=0.8)
    ax.bar(years[-1], values[-1], color="#aeb8bd", width=0.8)
    ax.set_ylabel(label)
    ax.grid(axis="y", color="#e8ecef", zorder=-1)
    ax.set_axisbelow(True)
    ax.ticklabel_format(axis="y", style="plain")
    ax.spines[["top", "right"]].set_visible(False)
axes[-1].set_xlabel("Observation year · 2018 ends March 27; ticker labels are not companies")
fig.suptitle("Quandl WIKI/PRICES archive coverage", fontsize=21)
fig.savefig(root / "coverage.png", dpi=145)
