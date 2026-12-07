"""Draw source-separated dated populations, without inventing issuer links."""

import json
from functools import lru_cache

LANES = (
    ("sec", "EDGAR periodic filers", "CIKs", "#345a71", 12500),
    ("wiki", "WIKI/PRICES", "ticker labels", "#48695c", 3600),
    ("yale", "Old NYSE (Yale)", "securities", "#8b714d", 700),
)


@lru_cache(maxsize=8)
def load_population(root):
    path = root / "population/year-to-date.json"
    return json.loads(path.read_text())["first_observations_per_day"] if path.exists() else {}


def as_of(data, day):
    iso = day.isoformat()
    out = {}
    for key, *_ in LANES:
        history = data.get(key, {}).get(str(day.year))
        out[key] = sum(n for d, n in history.items() if d <= iso) if history else None
    return out


def show_population(fig, text, data, day):
    counts = as_of(data, day)
    text(0.753, 0.854, "Observed populations", fontsize=19, weight="bold")
    text(0.753, 0.830, "One dot per source ID seen this year", fontsize=12)
    text(0.753, 0.808, "Separate source units; do not add.", fontsize=11, color="#525f69")
    axes = []
    for i, (key, title, unit, color, cap) in enumerate(LANES):
        top = 0.765 - i * 0.192
        count = counts[key]
        text(0.753, top, title, fontsize=14, weight="bold", color=color)
        detail = "No source coverage" if count is None else f"{count:,} {unit}"
        if key == "wiki" and day.isoformat() >= "2018-03-27" and count is not None:
            detail += " · through Mar 27"
        if key == "sec" and day.isoformat() > "2026-12-04" and count is not None:
            detail += " · through Dec 4"
        text(0.753, top - 0.022, detail, fontsize=12, color="#525f69")
        if count:
            cols = 144 if key == "sec" else 96 if key == "wiki" else 56
            ax = fig.add_axes([0.753, top - 0.144, 0.197, 0.116])
            ax.set(xlim=(-1, cols), ylim=(max(cap, count) // cols + 1, -1))
            ax.set_axis_off()
            ax.scatter(
                [j % cols for j in range(count)],
                [j // cols for j in range(count)],
                s=3.5 if key == "sec" else 4.1,
                color=color,
                marker="o",
                linewidths=0,
            )
            axes.append(ax)
    text(0.753, 0.224, "Dots show coverage, not", fontsize=11, color="#525f69")
    text(0.753, 0.204, "formation, merger, or active status.", fontsize=11, color="#525f69")
    return axes
