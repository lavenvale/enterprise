"""Build native Enterprise study views from the checked-out CSV evidence."""
import argparse
import csv
import hashlib
import io
import json
import math
import re
from datetime import date
from pathlib import Path

WEB = Path(__file__).resolve().parents[1]
GITHUB = "https://github.com/lavenvale/enterprise"


def dump(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n", encoding="utf-8")


def number(value):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) else None


def csv_plot(plot, raw):
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    spec = {key: value for key, value in plot.items() if key != "path"}
    kind = plot["kind"]
    if kind == "network":
        spec["frames"] = sorted({date.fromisoformat(row[plot["column"]]).isoformat() for row in rows})
    elif kind == "scatter":
        spec["rows"] = [
            [x, y, row[plot["label"]], row[plot["group"]]]
            for row in rows
            if (x := number(row[plot["x"]])) is not None and (y := number(row[plot["y"]])) is not None
        ]
    elif kind == "series":
        points = []
        for row in rows:
            values = [number(row[key]) for key in plot["y"].values()]
            if any(value is not None for value in values):
                points.append([int(row[plot["x"]]), values, "", row[plot["group"]], row[plot["select"]], []])
        spec["frames"] = [["", points]]
    else:
        raise ValueError(f"Unknown enterprise plot type: {kind}")
    return spec


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", required=True, type=Path)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--out", type=Path, default=WEB / "public/gallery")
    args = parser.parse_args()
    if not re.fullmatch("[a-f0-9]{40}(?:[a-f0-9]{24})?", args.revision):
        parser.error("--revision must be a complete Git source ID")

    config = json.loads((WEB / "scripts/gallery-sources.json").read_text(encoding="utf-8"))
    data = args.out / "data"
    data.mkdir(exist_ok=True, parents=True)
    result = []
    for figure in config["figures"]:
        id_ = figure["id"]
        if not re.fullmatch("[a-z0-9-]+", id_):
            raise ValueError(f"Invalid figure ID: {id_}")
        plot = config["plots"][id_]
        raw = (args.study / plot["path"]).read_bytes()
        spec = csv_plot(plot, raw)
        spec["inputSha256"] = hashlib.sha256(raw).hexdigest()
        dump(data / f"{id_}.json", spec)
        result.append({
            **figure,
            "source": f"{GITHUB}/blob/{args.revision}/{figure['source']}",
            "data": f"data/{id_}.json", "kind": spec["kind"], "related": None,
        })
    dump(args.out / "index.json", {"version": 2, "figures": result})
    print(f"Exported {len(result)} native enterprise studies")


if __name__ == "__main__":
    main()
