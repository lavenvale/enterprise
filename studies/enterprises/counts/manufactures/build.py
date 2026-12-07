"""Render the national manufacturing-establishment benchmarks; no interpolation."""

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
from matplotlib import font_manager
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter

HERE = Path(__file__).resolve().parent
STYLES = {
    ("factories_and_hand_neighborhood", 500): ("Factories and hand/neighborhood industries · $500 minimum", "#674B87", "o"),
    ("factories_only", 500): ("Factories only · $500 minimum", "#255574", "^"),
    ("factories_only", 5000): ("Factories only · $5,000 minimum", "#467658", "s"),
}


def render(font, output):
    font_manager.fontManager.addfont(font)
    face = font_manager.FontProperties(fname=font).get_name()
    if "Garamond" not in face:
        raise ValueError(f"Expected Garamond, found {face}")
    plt.rcParams.update(
        {
            "font.family": face,
            "text.color": "#172335",
            "axes.labelcolor": "#172335",
            "xtick.color": "#344459",
            "ytick.color": "#344459",
            "figure.facecolor": "white",
            "axes.facecolor": "white",
        }
    )
    with (HERE / "national-manufacturing-establishments.csv").open(newline="") as stream:
        data = [(int(r["year"]), int(r["establishments"]), r["coverage"], int(r["minimum_output_dollars"])) for r in csv.DictReader(stream)]
    assert len(data) == len({(y, scope, floor) for y, _, scope, floor in data}) == 22
    assert min(r[0] for r in data) == 1849 and max(r[0] for r in data) == 1939
    fig, (detail, window) = plt.subplots(2, 1, figsize=(10.5, 6.5), gridspec_kw={"height_ratios": (10, 1.4)})
    fig.subplots_adjust(left=0.105, right=0.968, bottom=0.16, top=0.73, hspace=0.48)
    fig.text(0.105, 0.955, "U.S. manufacturing establishments", fontsize=28, va="top")
    fig.text(0.105, 0.881, "Historical census benchmarks, 1849–1939 · Establishments, not companies", fontsize=15, va="top")
    handles = []
    for key, (label, color, marker) in STYLES.items():
        rows = [(y, n) for y, n, scope, floor in data if (scope, floor) == key]
        detail.scatter(*zip(*rows), s=64, color=color, marker=marker, zorder=3)
        handles.append(Line2D([], [], marker=marker, linestyle="none", color=color, markersize=8, label=label))
    fig.legend(
        handles=handles,
        loc="upper left",
        bbox_to_anchor=(0.099, 0.835),
        ncol=2,
        frameon=False,
        handletextpad=0.15,
        columnspacing=1.05,
        fontsize=12,
    )
    detail.set_xlim(1845, 1943)
    detail.set_ylim(0, 560000)
    detail.set_ylabel("Reported establishments", fontsize=13)
    detail.yaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value / 1000:,.0f}k" if value else "0"))
    detail.grid(axis="y", color="#E2E7EC", linewidth=0.9)
    for side in ("top", "right", "left"):
        detail.spines[side].set_visible(False)
    detail.spines["bottom"].set_color("#C4CED7")
    detail.tick_params(length=0, labelsize=12)
    detail.set_xticks([1849, 1859, 1869, 1879, 1889, 1899, 1909, 1919, 1929, 1939])
    window.set_xlim(1776, 2026)
    window.set_ylim(0, 1)
    window.hlines(0.5, 1776, 2026, color="#D8DFE7", linewidth=9, zorder=0)
    window.scatter(sorted({row[0] for row in data}), [0.5] * len({row[0] for row in data}), s=21, color="#344459", marker="|", zorder=3)
    window.set_yticks([])
    window.set_xticks([1776, 1849, 1939, 2026], labels=["1776", "1849", "1939", "2026"])
    for side in ("top", "bottom", "left", "right"):
        window.spines[side].set_visible(False)
    window.tick_params(length=0, labelsize=12)
    fig.text(0.105, 0.11, "Study window · Dark ticks mark sourced years; gray is not a zero count.", fontsize=12)
    fig.text(0.105, 0.06, "Source: U.S. Census Bureau, Historical Statistics of the United States, 1789–1945, series J 1.", fontsize=11)
    fig.savefig(output, dpi=168, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font", type=Path, default=HERE.parents[1] / "fonts" / "EBGaramond.ttf")
    parser.add_argument("--output", type=Path, default=HERE / "national-manufacturing-establishments.png")
    args = parser.parse_args()
    render(args.font, args.output)
