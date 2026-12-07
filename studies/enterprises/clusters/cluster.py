"""Exploratory K-means for December 2025 SEC financial observations."""

import argparse
import csv
import gzip
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.font_manager as fm
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parent
COLORS = ("#157a73", "#a6433b", "#315986", "#b18720", "#785496", "#407f9a", "#637641")
SEED = 42
MIN_GROUP = 15


def cluster(revenue, margin, limit):
    z = StandardScaler().fit_transform(np.column_stack([np.log10(revenue), np.arcsinh(margin / 0.10)]))
    trials = []
    fits = {}
    for k in range(2, min(limit, len(z) - 1) + 1):
        km = KMeans(k, random_state=SEED, n_init=40, algorithm="lloyd")
        labels = km.fit_predict(z)
        counts = Counter(labels)
        score = silhouette_score(z, labels, sample_size=min(2500, len(z)), random_state=SEED)
        eligible = min(counts.values()) >= max(2, math.ceil(len(z) * 0.015))
        trials.append(
            dict(k=k, inertia=float(km.inertia_), silhouette=float(score), smallest_cluster=int(min(counts.values())), eligible=eligible)
        )
        fits[k] = labels
    eligible = [trial for trial in trials if trial["eligible"]]
    if not eligible:
        raise ValueError("no candidate meets the minimum cluster size")
    selected = max(eligible, key=lambda row: (row["silhouette"], -row["k"]))
    lbl = fits[selected["k"]]
    order = sorted(set(lbl), key=lambda j: (float(np.median(revenue[lbl == j])), float(np.median(margin[lbl == j]))))
    mapping = {old: new for new, old in enumerate(order, start=1)}
    return np.array([mapping[j] for j in lbl]), trials, selected["k"]


def assess(members):
    r = np.array([float(x["revenue_usd"]) for x in members])
    m = np.array([float(x["net_income_usd"]) / float(x["revenue_usd"]) for x in members])
    return r, m


def aggregates(rows):
    by = defaultdict(list)
    for row in rows:
        by[row["sic_prefix"]].append(row)
    out = []
    for code, group in sorted(by.items()):
        rv, mg = assess(group)
        title, count = Counter(r["industry"] for r in group).most_common(1)[0]
        out.append(
            dict(
                sic_prefix=code,
                n=len(group),
                common_sec_industry=title,
                common_industry_count=count,
                median_revenue_usd=float(np.median(rv)),
                median_net_margin=float(np.median(mg)),
                cluster="",
                fit_status="fit" if len(group) >= MIN_GROUP else "low_n",
            )
        )
    return out


def write_csv(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def summaries(labels, revenue, margins):
    return [
        dict(
            cluster=int(c),
            n=int((labels == c).sum()),
            median_revenue_usd=float(np.median(revenue[labels == c])),
            median_net_margin=float(np.median(margins[labels == c])),
        )
        for c in sorted(set(labels))
    ]


def plot(rev, m, labels, groups, out):
    font = ROOT.parent / "fonts" / "EBGaramond.ttf"
    if not font.is_file():
        font = ROOT / "fonts" / "EBGaramond.ttf"
    fm.fontManager.addfont(str(font))
    plt.rcParams.update(
        {
            "font.family": "EB Garamond",
            "font.size": 15,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.labelcolor": "#172633",
            "text.color": "#172633",
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": "#9eabb3",
            "xtick.color": "#172633",
            "ytick.color": "#172633",
        }
    )
    fig, axes = plt.subplots(1, 2, figsize=(15.8, 7.4), gridspec_kw={"wspace": 0.22})
    fig.subplots_adjust(left=0.09, right=0.98, top=0.79, bottom=0.23)
    fig.text(0.09, 0.94, "Company and industry clusters", fontsize=34)
    fig.text(
        0.09,
        0.885,
        "SEC 10-K fiscal year ended Dec 2025 • U.S. exchange-linked filings • Nonfinancial cohort",
        fontsize=16,
        color="#475d6c",
    )
    axes[0].set_title(f"A   Issuer observations · n = {len(rev):,}", loc="left", fontsize=19, pad=13)
    axes[1].set_title(f"B   SIC-prefix medians · {len(groups)} eligible groups", loc="left", fontsize=19, pad=13)
    for ax in axes:
        ax.set_xscale("log")
        ax.set_yscale("symlog", linthresh=10)
        ax.axhline(0, color="#a4b3bb", lw=0.8)
        ax.grid(which="major", color="#e0e6e9", lw=0.7)
        ax.set_axisbelow(True)
        ax.set_xlabel("Annual revenue (USD, logarithmic)", labelpad=8)
        ax.set_ylabel("Net income / revenue (%, symmetric log)", labelpad=7)
        ax.xaxis.set_major_formatter(FuncFormatter(fmt_usd))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}%"))
    for c in sorted(set(labels)):
        keep = labels == c
        color = COLORS[c - 1]
        axes[0].scatter(rev[keep], m[keep] * 100, s=13, alpha=0.38, ec="none", c=color, rasterized=True)
        axes[0].scatter(
            [np.median(rev[keep])],
            [np.median(m[keep]) * 100],
            marker="D",
            s=57,
            c=color,
            edgecolor="white",
            lw=0.7,
            label=f"{c}  ·  {sum(keep):,}",
        )
    for g in groups:
        c = int(g["cluster"])
        axes[1].scatter(
            [g["median_revenue_usd"]],
            [g["median_net_margin"] * 100],
            s=28 + min(g["n"], 110),
            c=COLORS[c - 1],
            alpha=0.75,
            edgecolor="white",
            lw=0.65,
        )
    axes[1].set_xticks([1e8, 2.5e8, 5e8, 1e9, 2.5e9, 5e9])
    axes[1].xaxis.set_major_formatter(FuncFormatter(fmt_usd))
    # Annotate the two-digit SIC prefixes; choose stable screen-space offsets.
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    occupied = []
    screen = [axes[1].transData.transform((g["median_revenue_usd"], g["median_net_margin"] * 100)) for g in groups]
    from matplotlib.transforms import Bbox

    for g, point in zip(groups, screen, strict=True):
        pos = (g["median_revenue_usd"], g["median_net_margin"] * 100)
        for dx, dy in ((7, 7), (7, -11), (-18, 7), (-18, -11), (7, 20), (-18, 20), (16, -20), (-25, -20)):
            label = axes[1].annotate(g["sic_prefix"], pos, xytext=(dx, dy), textcoords="offset points", fontsize=10.5, color="#324858")
            box = label.get_window_extent(renderer).expanded(1.13, 1.13)
            overlaps_point = any(box.overlaps(Bbox.from_extents(px - 7, py - 7, px + 7, py + 7)) for px, py in screen)
            if not overlaps_point and not any(box.overlaps(old) for old in occupied):
                occupied.append(box)
                break
            label.remove()
    axes[0].legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.16),
        ncol=4,
        frameon=False,
        fontsize=13,
        markerscale=0.85,
        columnspacing=1.1,
        handletextpad=0.1,
    )
    keys = [
        plt.Line2D([], [], ls="", marker="o", markersize=6, color=COLORS[c - 1], label=f"{c}")
        for c in sorted({int(g["cluster"]) for g in groups})
    ]
    axes[1].legend(
        handles=keys,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.16),
        frameon=False,
        fontsize=13,
        ncol=5,
        handletextpad=0.1,
        columnspacing=1.05,
    )
    fig.text(
        0.09,
        0.065,
        "Exploratory groups use standardized log revenue and signed margin. Panel B fits its own clusters on group medians; colors do not correspond; labels are SIC prefixes.",
        fontsize=13,
        color="#475d6c",
    )
    fig.text(
        0.09,
        0.034,
        "No P/E imputation or causal, valuation, or investment labels. Source: SEC financial statements, EDGAR exchange file, and SEC SIC codes.",
        fontsize=13,
        color="#475d6c",
    )
    fig.savefig(out / "kmeans-sec-issuers.png", dpi=155, facecolor="white")
    fig.savefig(out / "kmeans-sec-issuers.pdf", facecolor="white")
    plt.close(fig)


def fmt_usd(v, _):
    for limit, suffix in ((10**12, "T"), (10**9, "B"), (10**6, "M")):
        if v >= limit:
            return f"${v / limit:g}{suffix}"
    return f"${v:g}"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, default=ROOT / "sec-issuer-observations.csv.gz")
    p.add_argument("--output", type=Path, default=ROOT)
    a = p.parse_args()
    with gzip.open(a.input, "rt", encoding="utf-8", newline="") as src:
        fit = [row for row in csv.DictReader(src) if row["fit_status"] == "fit"]
    assert len({r["cik"] for r in fit}) == len(fit)
    revenue, margins = assess(fit)
    groups = aggregates(fit)
    active = [g for g in groups if g["fit_status"] == "fit"]
    irv = np.array([g["median_revenue_usd"] for g in active])
    img = np.array([g["median_net_margin"] for g in active])
    with threadpool_limits(limits=1):
        issuer_labels, issuer_trials, issuer_k = cluster(revenue, margins, 7)
        industry_labels, industry_trials, industry_k = cluster(irv, img, 6)
    for row, c in zip(active, industry_labels, strict=True):
        row["cluster"] = int(c)
    results = [
        dict(
            cik=row["cik"],
            name=row["name"],
            sic=row["sic"],
            cluster=int(c),
            revenue_usd=row["revenue_usd"],
            net_income_usd=row["net_income_usd"],
            net_margin=f"{m:.10g}",
        )
        for row, c, m in zip(fit, issuer_labels, margins, strict=True)
    ]
    a.output.mkdir(parents=True, exist_ok=True)
    write_csv(a.output / "issuer-clusters.csv", results)
    write_csv(a.output / "industry-clusters.csv", groups)
    meta = dict(
        random_seed=SEED,
        restarts=40,
        cohort="December 2025 SEC 10-K nonfinancial overlap",
        n_issuers=len(results),
        n_eligible_industry_groups=len(active),
        min_issuer_per_group=MIN_GROUP,
        features=["log10(USD annual revenue)", "arcsinh(signed net margin / 0.10)"],
        issuer_k=issuer_k,
        industry_k=industry_k,
        issuer_trials=issuer_trials,
        industry_trials=industry_trials,
        issuer_clusters=summaries(issuer_labels, revenue, margins),
        industry_clusters=summaries(industry_labels, irv, img),
    )
    (a.output / "diagnostics.json").write_text(json.dumps(meta, indent=2) + "\n")
    plot(revenue, margins, issuer_labels, active, a.output)
    print(f"{len(results)} issuers ({issuer_k} clusters); {len(active)} industry groups ({industry_k} clusters)")


if __name__ == "__main__":
    main()
