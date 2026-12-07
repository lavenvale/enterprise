"""Render a fixed-layout NetworkX transaction graph and dated financial rings."""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from itertools import combinations
from pathlib import Path
from types import SimpleNamespace

import matplotlib

matplotlib.use("Agg")
import networkx as nx
from matplotlib import font_manager
from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyArrowPatch
from matplotlib.transforms import Bbox
from model import Company, ComparableTotals, load_companies, load_filings, load_transactions
from PIL import Image
from population_view import load_population, show_population

ROOT = Path(__file__).resolve().parent
AS_OF = date(2026, 12, 7)
US_START = date(1776, 1, 1)
PALETTE = {
    "bg": "#FFFFFF",
    "ink": "#20262C",
    "muted": "#525F69",
    "primary": "#345A71",
    "lavender": "#74828D",
    "soft": "#E4E8EA",
    "sage": "#48695C",
    "edge": "#89969B",
}
LABEL_PT = 10.5
RING_MAX = 0.53
MOVE_MAX = 0.36
TX_STYLES = {
    "merger": ("-", PALETTE["primary"]),
    "acquisition": ("-", PALETTE["edge"]),
    "assets": (":", PALETTE["primary"]),
    "asset-acquisition": (":", PALETTE["primary"]),
    "reorganization": ("--", PALETTE["primary"]),
    "spin-off": ("--", PALETTE["edge"]),
    "predecessor": ("--", PALETTE["primary"]),
    "formation": ("--", PALETTE["primary"]),
    "trust-breakup": ("--", PALETTE["primary"]),
    "trust-distribution": ("--", PALETTE["primary"]),
    "trust-divestiture": ("--", PALETTE["primary"]),
    "divestiture": ("--", PALETTE["edge"]),
}
RING_PE = "#634079"
RING_REVENUE = "#315D78"
RING_INCOME = "#49633F"
RINGS = (
    ("P/E · dated price ÷ trailing four-quarter diluted EPS", RING_PE, "-"),
    ("Revenue · reported USD", RING_REVENUE, "-"),
    ("Net income · USD, dashed for a loss", RING_INCOME, "-"),
)


def thesis_font():
    path = ROOT / "fonts/EBGaramond.ttf"
    font_manager.fontManager.addfont(path)
    plt.rcParams.update(
        {
            "font.family": font_manager.FontProperties(fname=path).get_name(),
            "text.color": PALETTE["ink"],
            "axes.unicode_minus": False,
            "svg.fonttype": "path",
        }
    )


def raw_data(root):
    companies = {v.company_id: v for v in load_companies(root / "transactions/entities.csv")}
    txs = load_transactions(root / "transactions/events.csv")
    history = defaultdict(list)
    for historical_path in [
        root / "transactions/historical-entities.csv",
        root / "transactions/formation-and-breakups.csv",
        root / "transactions/closure-events.csv",
        *sorted((root / "transactions/sector").glob("*-entities.csv")),
    ]:
        if not historical_path.exists():
            continue
        with historical_path.open(newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                when = date.fromisoformat(row["date"])
                if not US_START <= when <= AS_OF or not row["source_url"].startswith("https://"):
                    raise ValueError(f"Invalid historical reference: {row}")
                company = Company(**{k: row[k] for k in ("company_id", "name", "state", "state_basis", "source_url")})
                companies.setdefault(company.company_id, company)
                history[company.company_id].append((when, row["event"], row["source_url"]))
    for additional in [
        root / "transactions/historical-relationships.csv",
        root / "transactions/trust-relationships.csv",
        *sorted((root / "transactions/sector").glob("*-events.csv")),
    ]:
        if additional.exists():
            txs += load_transactions(additional)
    txs.sort(key=lambda v: (v.date, v.source_id, v.target_id, v.kind))
    filings = load_filings(root / "financials/observations.csv")
    graph = nx.MultiDiGraph()
    graph.add_nodes_from(sorted(companies))
    for tx in txs:
        if not {tx.source_id, tx.target_id} <= companies.keys() or tx.date > AS_OF:
            raise ValueError(f"Unknown or future transaction {tx}")
        graph.add_edge(tx.source_id, tx.target_id, kind=tx.kind, date=tx.date.isoformat(), source_url=tx.source_url, notes=tx.notes)
    unknown = {f.company_id for f in filings} - companies.keys()
    if unknown:
        raise ValueError(f"Financial observations lack entity records: {sorted(unknown)}")
    for node, refs in history.items():
        graph.nodes[node]["dated_history"] = json.dumps([(when.isoformat(), event, url) for when, event, url in sorted(refs)])
    return companies, txs, [f for f in filings if f.as_of <= AS_OF], graph, history


def xy(radius, angle):
    return radius * math.cos(angle), radius * math.sin(angle)


def make_layout(graph, scores):
    """Rank observed revenue in the core; spread neighbors in radial families."""
    undirected = nx.Graph(graph)
    ranked = sorted((i for i in graph if scores.get(i, 0) > 0), key=lambda i: (-scores[i], i))
    anchors = ranked[:8]
    solo = {i for i in graph if undirected.degree[i] == 0 and i not in anchors}
    for component in sorted(nx.connected_components(undirected), key=lambda c: min(c)):
        if not set(anchors) & component and not component <= solo:
            anchors.append(min(component, key=lambda n: (-undirected.degree[n], n)))
    if not anchors:
        raise ValueError("No graph anchors")
    n = len(anchors)
    angular_order = [i for i in range(n)]
    # Opposite sectors get consecutive revenue ranks; expansion doesn't spiral all big issuers onto one side.
    angular_order = angular_order[::2] + list(reversed(angular_order[1::2]))
    step = 2 * math.pi / n
    theta = {anchors[rank]: math.pi / 2 + step * index for index, rank in enumerate(angular_order)}
    pos, groups = {}, defaultdict(list)
    walks = {a: nx.single_source_shortest_path_length(undirected, a) for a in anchors}
    for node in sorted(graph):
        if node in theta or node in solo:
            continue
        candidates = [(walks[a][node], i, a) for i, a in enumerate(anchors) if node in walks[a]]
        distance, _, anchor = min(candidates)
        groups[anchor].append((distance, node))
    for rank, anchor in enumerate(anchors):
        radius = 1.15 + 0.44 * rank if rank < 8 else 5.35
        while any(math.dist(xy(radius, theta[anchor]), prior) < 1.14 for other, prior in pos.items() if other in theta):
            radius += 0.16
        pos[anchor] = xy(radius, theta[anchor])
        members = sorted(groups[anchor], key=lambda item: (item[0], -undirected.degree[item[1]], item[1]))
        width = max(3, min(6, math.ceil(math.sqrt(len(members)))))
        for offset, (depth, node) in enumerate(members):
            layer, column = divmod(offset, width)
            slot = (column / (width - 1) - 0.5) * 0.82 * step
            radius = (5.7 + 1.62 * layer + 0.18 * column + 0.26 * (depth - 1)) if rank < 8 else 7.5 + 1.4 * layer + 0.18 * column
            pos[node] = xy(radius, theta[anchor] + slot)
    for i, node in enumerate(sorted(solo)):
        points_per_ring = 22
        tier, offset = divmod(i, points_per_ring)
        width = min(points_per_ring, len(solo) - tier * points_per_ring)
        pos[node] = xy(10.7 + 1.9 * tier, 2 * math.pi * (offset + 0.45) / width)
    return pos, set(anchors)


def asof_metrics(filings, day, overview=False):
    fiscal, quotes = {}, {}
    for row in filings:
        if row.as_of > day:
            continue
        if row.revenue is not None or row.profit is not None:
            old = fiscal.get(row.company_id)
            if old is None or (row.period_end, row.as_of) > (old.period_end, old.as_of):
                fiscal[row.company_id] = row
        if row.pe_ratio is None or row.market_date is None or row.pe_ratio <= 0:
            continue
        if not overview and row.market_date.year != day.year:
            continue
        old = quotes.get(row.company_id)
        if old is None or row.market_date > old.market_date:
            quotes[row.company_id] = row
    # Old fiscal data aren't carried forward indefinitely into later economic eras.
    fiscal = {k: v for k, v in fiscal.items() if (day - v.period_end).days <= 550}
    if overview:
        quotes = {k: v for k, v in quotes.items() if (day - v.market_date).days <= 550}
    return fiscal, quotes


def place_labels(fig, ax, positions, companies, mobile):
    """Measure rendered rectangles once; retain only provably disjoint placements."""
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    fig_space = ax.get_window_extent(renderer).expanded(0.975, 0.975)
    trans = ax.transData
    occupied = []
    for name, (x, y) in positions.items():
        r = (RING_MAX + MOVE_MAX) if name in mobile else 0.12
        corners = trans.transform([(x - r, y - r), (x + r, y + r)])
        occupied.append(Bbox(corners).expanded(1.05, 1.05))
    label_at = {}
    all_nodes = sorted(positions, key=lambda n: (math.hypot(*positions[n]), n))
    for name in all_nodes:
        x, y = positions[name]
        label = companies[name].name
        artist = ax.text(x, y, label, fontsize=LABEL_PT, ha="center", va="center")
        best = None
        # Prefer text below the dot, then to its flanks, then outward around it.
        dirs = [-math.pi / 2, math.pi / 2, 0, math.pi, -math.pi / 4, -3 * math.pi / 4, math.pi / 4, 3 * math.pi / 4]
        dirs += [i * math.pi / 12 for i in range(24)]
        for stretch in (0.74, 0.94, 1.22, 1.60, 2.08, 2.65, 3.2, 3.8, 4.5, 5.35, 6.25):
            for angle in dirs:
                dx, dy = xy(stretch, angle)
                horizontal = "center" if abs(dx) < 0.02 else ("left" if dx > 0 else "right")
                artist.set_ha(horizontal)
                artist.set_position((x + dx, y + dy))
                actual = artist.get_window_extent(renderer)
                drift = abs(trans.transform((x + MOVE_MAX, y))[0] - trans.transform((x, y))[0]) if name in mobile else 0
                box = Bbox.from_extents(actual.x0 - 5 - drift, actual.y0 - 3 - drift, actual.x1 + 5 + drift, actual.y1 + 3 + drift)
                if all(fig_space.contains(*point) for point in box.get_points()) and not any(box.overlaps(old) for old in occupied):
                    best = (x + dx, y + dy, horizontal, stretch > 1.1, box)
                    break
            if best:
                break
        artist.remove()
        if best is None:
            raise ValueError(f"No collision-free position at fixed font size for {label}; enlarge figure")
        occupied.append(best[-1])
        label_at[name] = best[:4]
    boxes = occupied[len(positions) :]
    if any(a.overlaps(b) for a, b in combinations(boxes, 2)):
        raise AssertionError("Label rectangles must not overlap")
    return label_at


def fit_scale(value, unit, top):
    if value is None:
        return None
    return min(1.0, math.log1p(abs(float(value)) / unit) / math.log1p(top / unit))


def draw_ring(ax, pos, value, unit, upper, bounds, color, *, signed=False):
    q = fit_scale(value, unit, upper)
    if q is None:
        return
    low, high = bounds
    # Offsetting independent ring bands preserves the metric identity by radius.
    radius = low + q * (high - low)
    ax.add_patch(Circle(pos, radius, fill=False, color=color, linewidth=1.18, linestyle="--" if signed and value < 0 else "-", zorder=5))


def plot_bounds(pos):
    x, y = zip(*pos.values())
    return (min(x) - 4.25, max(x) + 4.25), (min(y) - 2.9, max(y) + 2.9)


def make_figure(pos, companies, anchors, mobile, *, population=False):
    size = max(1.0, math.sqrt(len(pos) / 62))
    fig = plt.figure(figsize=(20 * size, 15 * size), facecolor=PALETTE["bg"], dpi=110)
    ax = fig.add_axes([0.033, 0.172, 0.703 if population else 0.888, 0.700], facecolor=PALETTE["bg"], aspect="equal")
    xlim, ylim = plot_bounds(pos)
    ax.set(xlim=xlim, ylim=ylim)
    ax.set_axis_off()
    for increase in (1.0, 1.12, 1.29, 1.46):
        fig.set_size_inches(20 * size * increase, 15 * size * increase)
        try:
            labels = place_labels(fig, ax, pos, companies, mobile)
            return fig, ax, labels
        except ValueError as exc:
            failure = exc
    raise failure


def lifecycle(history, day):
    birth, death, dated = {}, {}, set()
    for name, refs in history.items():
        for when, event, _ in refs:
            kind = event.lower().strip().replace("_", "-")
            if kind in {
                "formation",
                "formed",
                "incorporation",
                "incorporated",
                "founded",
                "charter",
                "chartered",
                "government-charter",
                "formation-verified",
                "legal-formation",
                "verified-founding",
            } or kind.startswith(("charter-", "incorporat", "founded-", "issuer-formation")):
                if name not in birth or when < birth[name]:
                    birth[name] = when
            if kind in {
                "dissolution",
                "dissolved",
                "liquidation",
                "legal-dissolution",
                "issuer-cessation",
                "legal-termination",
                "dissolution-verified",
                "cessation",
                "expired-charter",
            } or kind.startswith("dissolution-effective"):
                if name not in death or when < death[name]:
                    death[name] = when
            elif when <= day:
                dated.add(name)
    return birth, death, dated


def revenue_motion(xy_target, annual, scale):
    """Small inward displacement from a fixed family sector, only on reported revenue."""
    x, y = xy_target
    radius = math.hypot(x, y)
    if annual is None or annual.revenue is None or not annual.revenue or radius < MOVE_MAX:
        return x, y
    magnitude = fit_scale(annual.revenue, 1e9, scale)
    offset = MOVE_MAX * magnitude
    return x * (1 - offset / radius), y * (1 - offset / radius)


def frame_calendar(txs, history, supplemental=()):
    years = set(date(year, 12, 31) for year in range(US_START.year, AS_OF.year))
    years.add(AS_OF)
    return sorted(years | set(supplemental) | {t.date for t in txs} | {value[0] for refs in history.values() for value in refs})


def draw(
    day,
    out,
    fig,
    ax,
    layout,
    labels,
    companies,
    txs,
    filings,
    anchors,
    data_channels,
    scales,
    history,
    *,
    overview=False,
    raster_dpi=None,
    population=None,
):
    ax.clear()
    xlim, ylim = plot_bounds(layout)
    ax.set(xlim=xlim, ylim=ylim, aspect="equal")
    ax.set_axis_off()
    counts, factory_counts, registry, valuation = data_channels
    fiscal, quotes = asof_metrics(filings, day, overview)
    if valuation:
        quotes = ttm_asof(valuation, day, overview)
    subset = [tx for tx in txs if tx.date <= day]
    birth, death, dated = lifecycle(history, day)
    active = set(fiscal) | set(quotes) | dated | {i for tx in subset for i in (tx.source_id, tx.target_id)}
    active = {n for n in active if (n not in birth or birth[n] <= day) and (n not in death or day < death[n])}
    # Keep just-superseded entities in faded event context on the day the edge appears.
    event_edges = [t for t in subset if t.date == day]
    event_only = {i for t in event_edges for i in (t.source_id, t.target_id)} - active
    pos = {n: revenue_motion(xy, fiscal.get(n) if n in active else None, scales["revenue"]) for n, xy in layout.items()}
    for tx in subset:
        if tx.date != day and not ({tx.source_id, tx.target_id} <= active):
            continue
        style, hue = TX_STYLES.get(tx.kind, ("--", PALETTE["muted"]))
        rg = sum(tx.source_id.encode() + tx.target_id.encode()) % 3 - 1
        tx_xy, rx_xy = pos[tx.source_id], pos[tx.target_id]
        ax.add_patch(
            FancyArrowPatch(
                tx_xy,
                rx_xy,
                arrowstyle="-|>",
                mutation_scale=8,
                connectionstyle=f"arc3,rad={rg * 0.05}",
                shrinkA=6,
                shrinkB=9,
                lw=1.45 if tx.date == day else 0.8,
                color=hue,
                linestyle=style,
                alpha=0.81 if tx.date == day else 0.53,
                zorder=2,
            )
        )
    for name in sorted(active | event_only):
        s, q = (fiscal.get(name), quotes.get(name)) if name in active else (None, None)
        p = pos[name]
        draw_ring(ax, p, s.profit if s else None, 1e9, scales["profit"], (0.15, 0.24), RING_INCOME, signed=True)
        draw_ring(ax, p, s.revenue if s else None, 1e9, scales["revenue"], (0.26, 0.37), RING_REVENUE)
        draw_ring(ax, p, q.pe_ratio if q else None, 1.0, scales["pe_ratio"], (0.40, RING_MAX), RING_PE)
        ax.add_patch(
            Circle(
                p,
                0.08 if name in anchors else 0.048,
                facecolor=PALETTE["ink"] if name in active else PALETTE["soft"],
                edgecolor="none",
                zorder=6,
            )
        )
        x, y, ha, leader = labels[name]
        x += p[0] - layout[name][0]
        y += p[1] - layout[name][1]
        if leader:
            ax.plot((p[0], x), (p[1], y), lw=0.45, alpha=0.52, color=PALETTE["muted"], zorder=3)
        ax.text(
            x,
            y,
            companies[name].name,
            fontsize=LABEL_PT,
            ha=ha,
            va="center",
            zorder=8,
            bbox={"facecolor": PALETTE["bg"], "edgecolor": "none", "pad": 0.6, "alpha": 0.96},
        )
    added = []
    if not active:
        ax.text(
            0.5,
            0.48,
            "No transaction or financial observations in this study yet",
            transform=ax.transAxes,
            ha="center",
            fontsize=21,
            color=PALETTE["muted"],
        )

    def text(*args, **kwargs):
        added.append(fig.text(*args, **kwargs))

    text(0.06, 0.95, "U.S. enterprise lineages", fontsize=32, weight="bold")
    text(0.06, 0.921, "Selected documented transactions · largest observed revenue toward the center", fontsize=16, color=PALETTE["muted"])
    text(
        0.94,
        0.949,
        day.isoformat() if overview or day.month != 12 or day.day != 31 else str(day.year),
        fontsize=27,
        ha="right",
        weight="bold",
    )
    count_year = day.year
    display = counts.get(count_year, []) if day.month == 12 and day.day == 31 else []
    if not display and overview and counts:
        count_year = max(counts)
        display = counts[count_year]
    count_str = " | ".join(f"{value:,} {label}" for label, value in display) if display else "No comparable firm total in this source year"
    text(0.06, 0.895, f"Count reference year {count_year}   ·   {count_str}", fontsize=13, color=PALETTE["muted"])
    if population:
        added.extend(show_population(fig, text, population, day))
    if overview and registry and not population:
        inset = fig.add_axes([0.928, 0.37, 0.047, 0.33], facecolor="white", zorder=1)
        inset.set_axis_off()
        cols = 34
        items = range(registry[0])
        inset.scatter(
            [i % cols for i in items],
            [i // cols for i in items],
            s=0.25,
            linewidth=0,
            c=["#697780" if i < registry[2] else "#CBD1D5" for i in items],
            alpha=0.58,
        )
        inset.set(xlim=(-1, cols), ylim=(-2, math.ceil(registry[0] / cols) + 1))
        added.append(inset)
        text(0.9515, 0.35, "One dot per filer", fontsize=8.4, ha="center", color=PALETTE["muted"])
        text(
            0.94,
            0.895,
            f"SEC directory · {registry[2]:,} filer IDs associated with named national exchanges",
            fontsize=12,
            ha="right",
            color=PALETTE["muted"],
        )
    if day.year in factory_counts and day.month == 12 and day.day == 31:
        entries = " / ".join(f"{v:,}" for _, v in factory_counts[day.year])
        text(
            0.94, 0.895, f"Census manufacturing establishments (different unit): {entries}", fontsize=11, ha="right", color=PALETTE["muted"]
        )
    text(
        0.94, 0.921, f"{len(active)} named nodes  ·  {len(subset)} recorded links to date", fontsize=14, ha="right", color=PALETTE["muted"]
    )
    added.append(
        fig.legend(
            handles=[Line2D([0], [0], color=color, ls=style, lw=2.4, label=label) for label, color, style in RINGS],
            bbox_to_anchor=(0.5, 0.146),
            loc="center",
            ncol=3,
            frameon=False,
            fontsize=12,
        )
    )
    edge_labels = [
        ("Acquisition", "acquisition"),
        ("Merger", "merger"),
        ("Formation, reorganization or divestiture", "reorganization"),
        ("Selected assets", "assets"),
    ]
    added.append(
        fig.legend(
            handles=[Line2D([0], [0], color=TX_STYLES[k][1], ls=TX_STYLES[k][0], lw=1.6, label=label) for label, k in edge_labels],
            bbox_to_anchor=(0.5, 0.117),
            loc="center",
            ncol=4,
            frameon=False,
            fontsize=11,
        )
    )
    q_text = f"{len(quotes)} dated TTM P/E observations" if quotes else "No verified close with four usable, already disclosed quarters"
    text(
        0.5,
        0.087,
        f"{q_text}  ·  {len(fiscal)} current-in-window annual filings  ·  Logarithmic radii; missing values leave rings absent",
        ha="center",
        fontsize=13,
        color=PALETTE["muted"],
    )
    outcome = []
    if valuation and valuation["filed"].get(day):
        outcome.append(f"{len(valuation['filed'][day])} earnings disclosures")
    if valuation and valuation["papers"].get(day):
        outcome.append(f"{valuation['papers'][day]} archived newspaper quotations (price only)")
    if valuation and valuation["quotes"].get(day):
        outcome.append(f"{len(valuation['quotes'][day])} verified dated TTM multiples")
    moments = len(event_edges) + sum(when == day for refs in history.values() for when, _, _ in refs)
    text(
        0.5,
        0.063,
        " · ".join(outcome)
        if outcome
        else f"{moments} archived events on this date; see the frame register."
        if moments
        else "Arrows point to recorded successors; confirmed dissolved entities leave the active view.",
        ha="center",
        fontsize=11,
        color=PALETTE["muted"],
    )
    left, right, y0 = 0.12, 0.88, 0.039

    def timeline_x(when):
        return left + (right - left) * (when - US_START).days / (AS_OF - US_START).days

    def timeline_line(x0, x1, hue, width):
        artist = Line2D([x0, x1], [y0, y0], transform=fig.transFigure, color=hue, lw=width)
        fig.add_artist(artist)
        added.append(artist)

    timeline_line(left, right, PALETTE["soft"], 3)
    first_evidence = min([txs[0].date] + [when for refs in history.values() for when, _, _ in refs])
    if day >= first_evidence:
        timeline_line(timeline_x(first_evidence), timeline_x(day), PALETTE["lavender"], 3)
    active_x = timeline_x(day)
    artist = Line2D([active_x], [y0], transform=fig.transFigure, marker="o", color=PALETTE["primary"], ms=5)
    fig.add_artist(artist)
    added.append(artist)
    text(left, 0.014, "1776", ha="center", fontsize=10, color=PALETTE["muted"])
    text(right, 0.014, f"As of {AS_OF.isoformat()}", ha="center", fontsize=10, color=PALETTE["muted"])
    text(
        0.5,
        0.014,
        f"First dated company evidence: {first_evidence.year}  ·  Pale span means no company observations in this sample",
        ha="center",
        fontsize=10,
        color=PALETTE["muted"],
    )
    fig.savefig(out, dpi=raster_dpi or fig.dpi, facecolor=PALETTE["bg"], format="png")
    for item in added:
        item.remove()


def integrations(root):
    counts = defaultdict(list)
    with (root / "counts/firm-counts.csv").open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["geography_id"] not in {"US", "US48"} or not row["firms"]:
                continue
            lab = {
                "bds_employer_firms": "U.S. employer firms (Census BDS)",
                "obe_historical_national": "national firms (OBE estimate)",
                "obe_1954_state_headquarters": "continental firms (headquarters estimate)",
            }[row["series"]]
            counts[int(row["year"])].append((lab, int(row["firms"])))
    factory_counts = defaultdict(list)
    factories = root / "counts/manufactures/national-manufacturing-establishments.csv"
    if factories.exists():
        with factories.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                year_key = next(c for c in row if c in {"year", "reporting_year", "reference_year"})
                value_key = next(c for c in row if c in {"establishments", "count", "establishment_count"})
                factory_counts[int(row[year_key])].append((row.get("series", ""), int(row[value_key])))
    listed = sorted((root / "listings").glob("*.csv.gz"))
    registry = None
    if listed:
        with gzip.open(listed[0], "rt", newline="", encoding="utf-8") as f:
            links = list(csv.DictReader(f))
        code = next((name for name in links[0] if name.lower() in {"cik", "cik_str", "filer_cik"}), None)
        if code is None:
            raise ValueError("Expected a CIK field in the SEC directory")
        exchanges = {"Nasdaq", "NYSE", "CBOE", "TXSE"}
        registry = (
            len({int(item[code]) for item in links}),
            len(links),
            len({int(item[code]) for item in links if item["exchange"] in exchanges}),
        )
    return counts, factory_counts, registry


def valuation_inputs(root):
    qpath = root / "financials/quarterly/pe-at-dated-closes.csv"
    if not qpath.exists():
        return None
    result = {"quotes": defaultdict(dict), "filed": defaultdict(set), "papers": defaultdict(int), "dates": set()}
    with qpath.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            d = date.fromisoformat(row["date"])
            result["dates"].add(d)
            if row["status"] == "ttm_known_at_dated_close" and row["pe_ratio"]:
                result["quotes"][d][row["company_id"]] = SimpleNamespace(pe_ratio=Decimal(row["pe_ratio"]), market_date=d)
    with (root / "financials/quarterly/events.csv").open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["status"] in {"quarterly_earnings_observed_price_not_carried", "annual_not_a_quarter"}:
                d = date.fromisoformat(row["date"])
                result["filed"][d].add(row["company_id"])
    paper_path = root / "sec-archives/newspaper-quotes.csv"
    if paper_path.exists():
        with paper_path.open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                d = date.fromisoformat(row["publication_date"])
                result["papers"][d] += 1
                result["dates"].add(d)
    # Animate every validated quote, newspaper issue, and the current year's
    # dated issuer releases. Earlier unmatched releases remain in the ledger.
    result["dates"].update(d for d in result["filed"] if d.year == AS_OF.year)
    return result


def ttm_asof(valuation, day, overview):
    if not overview and not valuation.get("month_end"):
        return valuation["quotes"].get(day, {})
    latest = {}
    for observed, quotes in sorted(valuation["quotes"].items()):
        if observed > day or (day - observed).days > 550:
            continue
        if valuation.get("month_end") and (observed.year, observed.month) != (day.year, day.month):
            continue
        for company, q in quotes.items():
            if not any(observed < filed <= day and company in entities for filed, entities in valuation["filed"].items()):
                latest[company] = q
    return latest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=ROOT)
    p.add_argument("--out", type=Path, default=ROOT)
    p.add_argument("--no-gif", action="store_true", help="Only write overview and the graph")
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    thesis_font()
    companies, txs, filings, graph, history = raw_data(args.data)
    counts, factory_counts, registry = integrations(args.data)
    valuation = valuation_inputs(args.data)
    population = load_population(args.data)
    scales = {
        name: max([1.0, *(abs(float(value)) for f in filings if (value := getattr(f, name)) is not None)])
        for name in ("profit", "revenue", "pe_ratio")
    }
    if valuation:
        scales["pe_ratio"] = max([1.0, *(float(q.pe_ratio) for values in valuation["quotes"].values() for q in values.values())])
    current, _ = asof_metrics(filings, AS_OF, overview=True)
    # Rank known active issuers by latest comparable reported revenue; no estimates for private firms.
    scores = {node: float(filing.revenue or 0) for node, filing in current.items()}
    pos, anchors = make_layout(graph, scores)
    fig, ax, labels = make_figure(pos, companies, anchors, {f.company_id for f in filings}, population=bool(population))
    for name, (x, y) in pos.items():
        person = companies[name]
        graph.nodes[name].update(
            name=person.name,
            state=person.state,
            state_basis=person.state_basis,
            source_url=person.source_url,
            x=x,
            y=y,
            label_x=labels[name][0],
            label_y=labels[name][1],
        )
    nx.write_graphml(graph, args.out / "enterprises.graphml")
    draw(
        AS_OF,
        args.out / "enterprises.png",
        fig,
        ax,
        pos,
        labels,
        companies,
        txs,
        filings,
        anchors,
        (counts, factory_counts, registry, valuation),
        scales,
        history,
        overview=True,
        population=population,
    )
    calendar = frame_calendar(txs, history, valuation["dates"] if valuation else ())
    if not args.no_gif:
        images = []
        for day in calendar:
            out = BytesIO()
            draw(
                day,
                out,
                fig,
                ax,
                pos,
                labels,
                companies,
                txs,
                filings,
                anchors,
                (counts, factory_counts, registry, valuation),
                scales,
                history,
                overview=day == AS_OF,
                raster_dpi=48,
                population=population,
            )
            with Image.open(out) as im:
                image = im.convert("RGB")
                image.thumbnail((1320, 990), Image.Resampling.LANCZOS)
                images.append(image.quantize(colors=128, dither=Image.Dither.NONE))
        delays = [500 if day.month == 12 and day.day == 31 else 250 for day in calendar]
        delays[-1] = 5000
        gif = args.out / "enterprises.gif"
        images[0].save(gif, save_all=True, append_images=images[1:], duration=delays, loop=0, disposal=1)
        with Image.open(gif) as im:
            assert im.n_frames == len(images) and im.info["loop"] == 0
            for i, expected in enumerate(images):
                im.seek(i)
                assert im.info["duration"] == delays[i]
                assert im.convert("RGB").tobytes() == expected.convert("RGB").tobytes()
    combinations_audit = []
    for tx in (v for v in txs if v.kind in {"merger", "acquisition"}):
        annual, _ = asof_metrics(filings, tx.date - timedelta(days=1))
        a, b = annual.get(tx.source_id), annual.get(tx.target_id)
        if not a or not b:
            combinations_audit.append(
                {
                    "date": tx.date.isoformat(),
                    "from": tx.source_id,
                    "to": tx.target_id,
                    "status": "not computed; standalone financials missing",
                }
            )
            continue
        try:
            total = ComparableTotals.from_filing(a) + ComparableTotals.from_filing(b)
        except ValueError as exc:
            combinations_audit.append({"date": tx.date.isoformat(), "from": tx.source_id, "to": tx.target_id, "status": str(exc)})
            continue
        combinations_audit.append(
            {
                "date": tx.date.isoformat(),
                "from": tx.source_id,
                "to": tx.target_id,
                "status": "illustrative sum of pre-deal standalone reports; not actual post-close results",
                "period_end": total.period_end.isoformat(),
                "currency": total.currency,
                "revenue": str(total.revenue) if total.revenue is not None else None,
                "profit": str(total.profit) if total.profit is not None else None,
                "pe_ratio": str(total.pe_ratio) if total.pe_ratio is not None else None,
            }
        )
    (args.out / "illustrative-combinations.json").write_text(json.dumps(combinations_audit, indent=2) + "\n")
    with (args.out / "frame-coverage.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "year",
                "plotted_cutoff",
                "transactions_accumulated",
                "companies_with_dated_archival_evidence",
                "annual_filings_in_window",
                "dated_market_pe",
                "firm_count_series",
                "manufacturing_count_rows",
                "sec_directory_on_frame",
                "formation_markers_today",
                "closure_markers_today",
            ]
        )
        for day in calendar:
            annual, quotes = asof_metrics(filings, day, overview=day == AS_OF)
            if valuation:
                quotes = ttm_asof(valuation, day, day == AS_OF)
            born, closed, obs = lifecycle(history, day)
            writer.writerow(
                [
                    day.year,
                    day.isoformat(),
                    sum(t.date <= day for t in txs),
                    sum(any(v[0] <= day for v in listed) for listed in history.values()),
                    len(annual),
                    len(quotes),
                    len(counts.get(day.year, [])) if day.month == 12 and day.day == 31 else 0,
                    len(factory_counts.get(day.year, [])) if day.month == 12 and day.day == 31 else 0,
                    bool(day == AS_OF and registry),
                    sum(v == day for v in born.values()),
                    sum(v == day for v in closed.values()),
                ]
            )
    f, pes = asof_metrics(filings, AS_OF, overview=True)
    if valuation:
        pes = ttm_asof(valuation, AS_OF, True)
    (args.out / "graph-audit.json").write_text(
        json.dumps(
            {
                "as_of": AS_OF.isoformat(),
                "entities": len(companies),
                "transactions": len(txs),
                "archival_company_entities": len(history),
                "first_dated_transaction": txs[0].date.isoformat(),
                "last_dated_transaction": txs[-1].date.isoformat(),
                "fixed_node_label_size_pt": LABEL_PT,
                "label_overlaps": 0,
                "financial_count_as_of": len(f),
                "market_count_in_550_day_window": len(pes),
                "calendar_years": len({d.year for d in calendar}),
                "animation_frames": len(calendar),
                "archive_newspaper_price_rows": sum(valuation["papers"].values()) if valuation else 0,
                "dated_ttm_quote_count": sum(len(q) for q in valuation["quotes"].values()) if valuation else 0,
                "count_reference_years": sorted(counts),
                "latest_sec_directory_counts": registry,
                "ring_scale_maxima": scales,
            },
            indent=2,
        )
        + "\n"
    )
    plt.close(fig)


if __name__ == "__main__":
    main()
