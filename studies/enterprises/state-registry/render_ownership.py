"""Render the reviewed Diamond Green Diesel group without implying dates between reports."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch

HERE = Path(__file__).resolve().parent
LEDGER = json.loads((HERE / "ownership.json").read_text())
positions = {
    "CIK:0001035002": (0.21, 0.83),
    "CIK:0000916540": (0.79, 0.83),
    "DISCLOSED:DE:diamond-alternative": (0.21, 0.61),
    "DISCLOSED:DE:darling-green": (0.79, 0.61),
    "DISCLOSED:DE:dgd-holdings": (0.5, 0.34),
    "DISCLOSED:DE:dgd": (0.5, 0.13),
}
dates = {"2024-12-31", "2025-01-01", "2023-06-15"}
fig, ax = plt.subplots(figsize=(10, 5))
ax.set(xlim=(0, 1), ylim=(0, 1))
ax.axis("off")
ink, primary, pale = "#273241", "#355775", "#f2f5f8"
fig.text(0.5, 0.94, "Diamond Green Diesel: disclosed corporate relationships", ha="center", fontsize=17, color=ink)
fig.text(0.5, 0.04, "Dates are separate filing observations, not proof of continuous ownership.", ha="center", fontsize=10, color=ink)
for owner, child, kind, observed, percent, _source, _locator in LEDGER["claims"]:
    if observed not in dates:
        continue
    ox, oy = positions[owner]
    cx, cy = positions[child]
    patch = FancyArrowPatch((ox, oy - 0.04), (cx, cy + 0.04), arrowstyle="-|>", color=primary, mutation_scale=13)
    ax.add_patch(patch)
    x = (ox + cx) / 2 + (0.11 if ox == cx else -0.015 if ox < cx else 0.015)
    qualifier = " indirect" if kind.startswith("indirect") else " units" if kind == "member" else ""
    ax.text(
        x,
        (oy + cy) / 2,
        f"{percent}%{qualifier} · {observed}",
        ha="center",
        va="center",
        fontsize=8,
        color=ink,
        bbox={"facecolor": "white", "edgecolor": "none", "pad": 2},
    )
for node, point in positions.items():
    ax.text(
        *point,
        LEDGER["entities"][node],
        ha="center",
        va="center",
        fontsize=11,
        color=ink,
        bbox={"boxstyle": "round,pad=.5", "facecolor": pale, "edgecolor": primary},
    )
plt.rcParams["svg.hashsalt"] = "gvmt-state-registry-pilot"
plt.rcParams["svg.fonttype"] = "none"
fig.savefig(HERE / "ownership.svg", metadata={"Date": None})
