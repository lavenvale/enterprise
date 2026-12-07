"""Render the same enterprise study at a monthly cadence from 1776."""

import argparse
import calendar
import csv
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from io import BytesIO
from pathlib import Path

from build import (
    AS_OF,
    ROOT,
    US_START,
    asof_metrics,
    draw,
    integrations,
    make_figure,
    make_layout,
    raw_data,
    thesis_font,
    ttm_asof,
    valuation_inputs,
)
from PIL import GifImagePlugin, Image, ImageChops
from population_view import as_of, load_population

CONTEXT = None


def dates_for(start_year, end):
    return [
        min(date(y, m, calendar.monthrange(y, m)[1]), end)
        for y in range(start_year, end.year + 1)
        for m in range(1, 13)
        if date(y, m, 1) <= end
    ]


def initialize():
    global CONTEXT
    thesis_font()
    companies, txs, filings, graph, history = raw_data(ROOT)
    counts, factories, registry = integrations(ROOT)
    valuation = valuation_inputs(ROOT)
    if valuation:
        valuation["month_end"] = True
    population = load_population(ROOT)
    scales = {
        name: max([1.0, *(abs(float(value)) for f in filings if (value := getattr(f, name)) is not None)])
        for name in ("profit", "revenue", "pe_ratio")
    }
    if valuation:
        scales["pe_ratio"] = max([1.0, *(float(q.pe_ratio) for pool in valuation["quotes"].values() for q in pool.values())])
    current, _ = asof_metrics(filings, AS_OF, overview=True)
    positions, anchors = make_layout(graph, {node: float(f.revenue or 0) for node, f in current.items()})
    fig, ax, labels = make_figure(positions, companies, anchors, {f.company_id for f in filings}, population=bool(population))
    CONTEXT = (
        fig,
        ax,
        positions,
        labels,
        companies,
        txs,
        filings,
        anchors,
        (counts, factories, registry, valuation),
        scales,
        history,
        population,
    )


def render(day):
    *args, population = CONTEXT
    canvas = BytesIO()
    draw(day, canvas, *args, overview=day == AS_OF, raster_dpi=35, population=population)
    canvas.seek(0)
    with Image.open(canvas) as asset:
        rgb = asset.convert("RGB")
        rgb.thumbnail((1000, 750), Image.Resampling.LANCZOS)
    out = BytesIO()
    rgb.save(out, format="PNG", compress_level=1)
    return out.getvalue()


def image_from(payload):
    with Image.open(BytesIO(payload)) as asset:
        return asset.copy()


def write_gif(path, rendered, palette, total):
    # Fixed palette makes unchanged regions exact across frames. Write only
    # the bounding rectangle of changes; not all 3,012 full canvases in RAM.
    previous = None
    verified = []
    with path.open("wb") as stream:
        for i, payload in enumerate(rendered):
            frame = image_from(payload).quantize(palette=palette, dither=Image.Dither.NONE)
            duration = 5000 if i == total - 1 else 250
            if previous is None:
                header, _ = GifImagePlugin.getheader(frame, info={"loop": 0})
                for chunk in header:
                    stream.write(chunk)
                box = (0, 0, *frame.size)
            else:
                box = ImageChops.difference(frame, previous).getbbox()
                if box is None:
                    raise ValueError(f"Expected a distinct date label on frame {i}")
            patch = frame.crop(box)
            options = {}
            if previous is not None:
                delta = ImageChops.difference(frame, previous).crop(box)
                # Reserve palette index 255 for pixels unchanged from the last frame.
                if frame.histogram()[255] or previous.histogram()[255]:
                    raise ValueError("Transparency index must not encode an actual pixel")
                unchanged = Image.frombytes("L", delta.size, delta.tobytes()).point([255] + [0] * 255)
                patch.paste(255, (0, 0, *patch.size), unchanged)
                options["transparency"] = 255
            for chunk in GifImagePlugin.getdata(patch, offset=box[:2], duration=duration, disposal=1, **options):
                stream.write(chunk)
            previous = frame
            # Verify exact decoded pixels with a compact hash of RGB output.
            import hashlib

            verified.append(hashlib.sha256(frame.convert("RGB").tobytes()).digest())
        stream.write(b";")
    with Image.open(path) as gif:
        assert gif.n_frames == total and gif.info["loop"] == 0
        for i, expected in enumerate(verified):
            gif.seek(i)
            assert gif.info["duration"] == (5000 if i == total - 1 else 250)
            assert hashlib.sha256(gif.convert("RGB").tobytes()).digest() == expected


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT)
    p.add_argument("--start-year", type=int, default=US_START.year)
    p.add_argument("--workers", type=int, default=4)
    a = p.parse_args()
    if not US_START.year <= a.start_year <= AS_OF.year or a.workers < 1:
        p.error("Expected a year on the U.S. timeline and a positive worker count")
    a.out.mkdir(parents=True, exist_ok=True)
    dates = dates_for(a.start_year, AS_OF)
    initialize()
    latest = image_from(render(AS_OF))
    palette = latest.quantize(colors=128, dither=Image.Dither.NONE)
    output = a.out / "enterprises-monthly.gif"
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        write_gif(output, pool.map(render, dates, chunksize=8), palette, len(dates))
    valuation = CONTEXT[-4][-1]
    population = CONTEXT[-1]
    with (a.out / "monthly-coverage.csv").open("w", newline="", encoding="utf-8") as stream:
        w = csv.writer(stream, lineterminator="\n")
        w.writerow(
            [
                "frame_date",
                "valid_same_month_ttm_snapshot_quotes",
                "company_and_price_date",
                "ytd_edgar_ciks",
                "ytd_wiki_tickers",
                "ytd_old_nyse_securities",
            ]
        )
        for day in dates:
            quotes = ttm_asof(valuation, day, day == AS_OF) if valuation else {}
            pop = as_of(population, day)
            w.writerow(
                [
                    day.isoformat(),
                    len(quotes),
                    ";".join(f"{k}:{v.market_date}" for k, v in sorted(quotes.items())),
                    pop["sec"],
                    pop["wiki"],
                    pop["yale"],
                ]
            )
    print(f"{len(dates)} verified monthly frames at 250 ms; final 5000 ms: {output}")


if __name__ == "__main__":
    main()
