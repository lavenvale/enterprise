"""Build sourced national and state firm-count series and Garamond charts."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = "https://www2.census.gov/programs-surveys/bds/tables/time-series/2023/"
STATE_CODES = dict(
    x.split(":", 2)[::2]
    for x in """
01:AL:Alabama,02:AK:Alaska,04:AZ:Arizona,05:AR:Arkansas,06:CA:California,
08:CO:Colorado,09:CT:Connecticut,10:DE:Delaware,11:DC:District of Columbia,12:FL:Florida,
13:GA:Georgia,15:HI:Hawaii,16:ID:Idaho,17:IL:Illinois,18:IN:Indiana,
19:IA:Iowa,20:KS:Kansas,21:KY:Kentucky,22:LA:Louisiana,23:ME:Maine,
24:MD:Maryland,25:MA:Massachusetts,26:MI:Michigan,27:MN:Minnesota,28:MS:Mississippi,
29:MO:Missouri,30:MT:Montana,31:NE:Nebraska,32:NV:Nevada,33:NH:New Hampshire,
34:NJ:New Jersey,35:NM:New Mexico,36:NY:New York,37:NC:North Carolina,38:ND:North Dakota,
39:OH:Ohio,40:OK:Oklahoma,41:OR:Oregon,42:PA:Pennsylvania,44:RI:Rhode Island,
45:SC:South Carolina,46:SD:South Dakota,47:TN:Tennessee,48:TX:Texas,49:UT:Utah,
50:VT:Vermont,51:VA:Virginia,53:WA:Washington,54:WV:West Virginia,55:WI:Wisconsin,
56:WY:Wyoming
""".replace("\n", "").split(",")
)
BDS_FILES = {
    "bds2023.csv": "1278adb3a89d6d16950f8bdd0097de2dd9545934bd3f969bb86fa6057b430978",
    "bds2023_st.csv": "9e0c86610ee685c2f7c8c4dec60bd213177cd8644fe539e5f66457efc8ef603c",
}
COLUMNS = ["series", "year", "geography", "geography_id", "firms", "precision", "status"]
COLORS = {
    "canvas": "#FFFFFF",
    "ink": "#20262C",
    "muted": "#525F69",
    "primary": "#345A71",
    "lavender": "#74828D",
    "soft": "#E4E8EA",
    "sage_ink": "#48695C",
    "sage": "#89969B",
}


def bds_raw(filename: str, cache: Path | None) -> str:
    if cache is not None:
        data = (cache / filename).read_bytes()
    else:
        with urllib.request.urlopen(BASE + filename, timeout=30) as source:
            data = source.read()
    if hashlib.sha256(data).hexdigest() != BDS_FILES[filename]:
        raise ValueError(f"Official source {filename} no longer matches its pinned edition")
    return data.decode("utf-8-sig")


def normalize(cache: Path | None) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for filename in BDS_FILES:
        for record in csv.DictReader(io.StringIO(bds_raw(filename, cache))):
            code = record.get("st")
            if code is not None and code not in STATE_CODES:
                continue
            count = int(record["firms"])
            if count <= 0:
                raise ValueError("Unexpected nonpositive count in the 2023 all-industry BDS tables")
            rows.append(
                dict(
                    zip(
                        COLUMNS,
                        (
                            "bds_employer_firms",
                            int(record["year"]),
                            STATE_CODES[code] if code else "United States",
                            code or "US",
                            count,
                            1,
                            "reported",
                        ),
                        strict=True,
                    )
                )
            )
    hist = json.loads((HERE / "historical-transcription.json").read_text())
    historical_national = hist["series_v13_thousands"]
    for year, count in historical_national.items():
        rows.append(
            dict(
                zip(
                    COLUMNS,
                    (
                        "obe_historical_national",
                        int(year),
                        "United States",
                        "US",
                        count * 1000,
                        1000,
                        "estimated",
                    ),
                    strict=True,
                )
            )
        )
    regional_data = hist["scb_state_thousands"]
    continental = regional_data["Continental United States"]
    regions = hist["scb_regions"]
    for i, year in enumerate(range(1944, 1955)):
        if abs(sum(regional_data[region][i] for region in regions) - continental[i]) > 0.4:
            raise ValueError(f"{year}: printed regional totals fail continental reconciliation")
        for region, names in regions.items():
            if abs(sum(regional_data[name][i] for name in names) - regional_data[region][i]) > 0.3 + 1e-6:
                raise ValueError(f"{region} {year}: state figures exceed rounding allowance")
        rows.append(
            dict(
                zip(
                    COLUMNS,
                    (
                        "obe_1954_state_headquarters",
                        year,
                        "Continental United States",
                        "US48",
                        round(continental[i] * 1000),
                        100,
                        "estimated",
                    ),
                    strict=True,
                )
            )
        )
        for code, name in STATE_CODES.items():
            count = regional_data.get(name)
            if count is None and code not in ("02", "15"):
                raise ValueError(f"Missing historical scan row for {name}")
            rows.append(
                dict(
                    zip(
                        COLUMNS,
                        (
                            "obe_1954_state_headquarters",
                            year,
                            name,
                            code,
                            round(count[i] * 1000) if count is not None else "",
                            100,
                            "estimated" if count is not None else "not_a_state",
                        ),
                        strict=True,
                    )
                )
            )
    keys = {(r["series"], r["year"], r["geography_id"]) for r in rows}
    if len(keys) != len(rows) or len(rows) != 46 * 52 + 35 + 11 * 52:
        raise ValueError(f"Unexpected coverage: {len(rows)} rows")
    for year in range(1978, 2024):
        expected = {("bds_employer_firms", year, code) for code in (*STATE_CODES, "US")}
        if not expected.issubset(keys):
            raise ValueError(f"Missing BDS rows: {expected - keys}")
    return sorted(rows, key=lambda r: (r["series"], r["geography_id"], r["year"]))


def plot(rows: list[dict[str, object]], out: Path, font: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib import font_manager
    from matplotlib.colors import LinearSegmentedColormap, LogNorm
    from matplotlib.ticker import FuncFormatter, MultipleLocator

    font_manager.fontManager.addfont(font)
    family = font_manager.FontProperties(fname=font).get_name()
    if "Garamond" not in family:
        raise ValueError(f"Expected Garamond, received {family}")
    c = COLORS
    plt.rcParams.update(
        {
            "font.family": family,
            "text.color": c["ink"],
            "axes.labelcolor": c["ink"],
            "xtick.color": c["muted"],
            "ytick.color": c["muted"],
            "axes.edgecolor": c["lavender"],
            "figure.facecolor": c["canvas"],
            "axes.facecolor": c["canvas"],
            "font.size": 12,
        }
    )
    lookup = {(r["series"], r["geography_id"], r["year"]): r["firms"] for r in rows}
    fig = plt.figure(figsize=(13, 16), layout="constrained")
    fig.suptitle("How many firms operated in the United States?", x=0.02, ha="left", fontsize=29)
    axes = fig.subplot_mosaic(
        [["coverage", "coverage", "coverage"], ["national", "national", "national"], ["historical", "modern", "color"]],
        gridspec_kw={"height_ratios": [0.46, 1, 5], "width_ratios": [1.25, 3.3, 0.18]},
    )
    coverage = axes["coverage"]
    coverage.set_title("Published count coverage | 1776 to Dec. 7, 2026", loc="left", fontsize=15)
    records = [
        (1929, 1963, "Historical U.S. estimate", c["sage_ink"]),
        (1944, 1954, "Historical state estimates", c["sage"]),
        (1978, 2023, "Census BDS, states + U.S.", c["primary"]),
    ]
    for y, (start, end, _, color) in enumerate(records):
        coverage.hlines(y, 1776, 2026, color=c["soft"], lw=4)
        coverage.hlines(y, start, end, color=color, lw=7)
    coverage.set_xlim(1776, 2026)
    coverage.set_ylim(2.6, -0.6)
    coverage.set_yticks(range(3), [r[2] for r in records], fontsize=10)
    coverage.set_xticks([1776, 1826, 1876, 1926, 1976, 2026])
    coverage.tick_params(axis="y", length=0)
    coverage.spines[["top", "left", "right"]].set_visible(False)
    ax = axes["national"]
    for series, ident, years, color, label in (
        ("obe_historical_national", "US", range(1929, 1964), c["sage_ink"], "Historical operating-firm estimate"),
        ("bds_employer_firms", "US", range(1978, 2024), c["primary"], "Census employer-firm count"),
    ):
        values = [lookup[series, ident, y] / 1e6 for y in years]
        ax.plot(years, values, color=color, lw=2.4, label=label)
        ax.scatter([years[-1]], [values[-1]], color=color, s=28, zorder=3)
        ax.annotate(f"{values[-1]:.2f}M", xy=(years[-1], values[-1]), xytext=(7, -3), textcoords="offset points", color=color, fontsize=11)
    ax.set_title("Published national totals | different populations; not spliced", loc="left", fontsize=15)
    ax.set_xlim(1928, 2028)
    ax.xaxis.set_major_locator(MultipleLocator(10))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda n, _: f"{n:g}M"))
    ax.grid(axis="y", color=c["soft"], lw=1)
    ax.legend(frameon=False, loc="upper left", ncols=2, fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    palette = LinearSegmentedColormap.from_list("lavenvale_firms", [c["soft"], c["lavender"], c["primary"], c["ink"]])
    palette.set_bad("#e3e2e3")
    norm = LogNorm(vmin=3000, vmax=850000)
    ids = [code for code in STATE_CODES if code != "11"] + ["11"]
    ids = sorted(ids[:-1], key=STATE_CODES.__getitem__) + ["11"]
    for pane, series, years, step, title in (
        ("historical", "obe_1954_state_headquarters", range(1944, 1955), 2, "Historical | reporting headquarters"),
        ("modern", "bds_employer_firms", range(1978, 2024), 5, "Census BDS | firms operating in each state"),
    ):
        ax = axes[pane]
        data = np.array([[lookup[series, code, year] or np.nan for year in years] for code in ids], dtype=float)
        img = ax.imshow(data, aspect="auto", interpolation="nearest", cmap=palette, norm=norm)
        ax.set_title(title, loc="left", fontsize=14, pad=10)
        ax.set_xticks(range(0, len(years), step), [str(y) for y in years[::step]], rotation=38, ha="right")
        ax.set_yticks(range(len(ids)), [STATE_CODES[cid] for cid in ids] if pane == "historical" else [])
        ax.tick_params(axis="y", length=0, labelsize=9)
        ax.set_xlabel("Grey = not yet a state" if pane == "historical" else "Multi-state firms can appear in more than one row.")
        ax.axhline(len(ids) - 1.5, color=c["canvas"], lw=1.4)
        if pane == "modern":
            latest = ax.twinx()
            latest.set_ylim(ax.get_ylim())
            latest.set_yticks(range(len(ids)), [f"{int(v):,}" for v in data[:, -1]])
            latest.tick_params(axis="y", length=0, pad=3, labelsize=8)
            latest.set_title("2023 count", fontsize=9, loc="right", y=1.0, x=1.06)
            latest.spines[:].set_visible(False)
    cb = fig.colorbar(img, cax=axes["color"], ticks=[3000, 10000, 30000, 100000, 300000, 850000])
    cb.ax.yaxis.set_major_formatter(FuncFormatter(lambda n, _: f"{n / 1000:g}k"))
    cb.ax.tick_params(labelsize=9)
    cb.set_label("Firms, logarithmic scale", fontsize=10)
    fig.supxlabel(
        "Sources: U.S. Census Bureau BDS (2023 release), Office of Business Economics (1954), and Historical Statistics series V13.",
        fontsize=10,
        color=c["muted"],
        x=0.015,
        ha="left",
    )
    fig.savefig(out, dpi=150, metadata={"Description": f"Typeface: {family}. Counts by series; no interpolation."})
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, help="Use locally downloaded official BDS CSVs")
    parser.add_argument("--font", type=Path, default=HERE.parent / "fonts" / "EBGaramond.ttf")
    parser.add_argument("--out-dir", type=Path, default=HERE)
    parser.add_argument("--plot-only", action="store_true", help="Re-render the committed normalized CSV offline")
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    if args.plot_only:
        with (HERE / "firm-counts.csv").open(encoding="utf-8", newline="") as stream:
            rows = [{**row, "year": int(row["year"]), "firms": int(row["firms"]) if row["firms"] else ""} for row in csv.DictReader(stream)]
    else:
        rows = normalize(args.source_dir)
        with (args.out_dir / "firm-counts.csv").open(mode="w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    plot(rows, args.out_dir / "firm-counts.png", args.font)
    print(f"Wrote {len(rows)} count / status rows and verified Garamond plot")


if __name__ == "__main__":
    main()
