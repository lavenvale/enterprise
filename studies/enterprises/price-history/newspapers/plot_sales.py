"""Render paired sales from the cited October 1929 exchange table."""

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
with (root / "nyse-october-1929.csv").open(newline="") as stream:
    rows = list(csv.DictReader(stream))
left = "oct_01_1929_sale_usd"
right = "oct_31_1929_sale_usd"
rows.sort(key=lambda r: float(r[left]))
before = [float(r[left]) for r in rows]
after = [float(r[right]) for r in rows]
fig, ax = plt.subplots(figsize=(10, 7.4), layout="constrained", facecolor="white")
for y, (a, b) in enumerate(zip(before, after)):
    ax.plot([a, b], [y, y], color="#bbc4c9", lw=1.1)
ax.scatter(before, range(len(rows)), facecolor="white", edgecolor="#496a77", label="Oct. 1", zorder=3)
ax.scatter(after, range(len(rows)), color="#284451", label="Oct. 31", zorder=4)
ax.set_yticks(range(len(rows)), [r["security_name"] + " · " + r["share_class"] for r in rows], fontsize=10)
ax.set_xlabel("Printed sale price, nominal dollars per share")
ax.spines[["top", "right", "left"]].set_visible(False)
ax.legend(loc="lower right", frameon=False)
ax.grid(axis="x", color="#edf0f1")
ax.set_axisbelow(True)
fig.suptitle("NYSE railroad securities in the October 1929 table", fontsize=20)
ax.set_title("Source: Bank and Quotation Record, November 8, 1929, FRASER PDF p. 30", fontsize=11)
fig.savefig(root / "nyse-october-1929.png", dpi=145)
