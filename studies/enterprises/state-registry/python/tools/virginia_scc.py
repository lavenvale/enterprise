"""Export reviewed Virginia SCC capture rows into canonical registry shards."""

import argparse
import csv
import gzip
import hashlib
import io
import json
import sqlite3
from itertools import islice
from pathlib import Path

from gvmt_registry import get_adapter

ENTITIES = {
    "corporation": "Corporation",
    "general-partnership": "General partnership",
    "limited-partnership": "Limited partnership",
    "business-trusts": "Business trust",
}
PAGE = 5000


def prepare(capture: Path, output: Path, dataset: str) -> Path:
    source = get_adapter("VA").source("scc-" + dataset)
    output.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(capture.resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.execute("BEGIN")  # consistent snapshot while the collector advances
        meta = {key: json.loads(value) for key, value in db.execute("SELECT key,value FROM metadata")}
        provenance = meta["provenance"]
        checkpoint = meta["checkpoint"]
        if provenance["dataset"] != dataset or provenance["endpoint"] != source.url.split("?")[0]:
            raise ValueError("Capture dataset or endpoint does not match the registry source")
        if source.url != f"{provenance['endpoint']}?resource_id={provenance['resource_id']}":
            raise ValueError("Capture publisher resource does not match the registry source")
        version = provenance["resource_id"] + "@" + provenance["publisher_revision"]
        if checkpoint["count"] != checkpoint["total"] and checkpoint["count"] % PAGE:
            raise ValueError("Partial capture must end at a complete source page")
        manifest = dict(version=version, expected_rows=checkpoint["total"], imported_rows=checkpoint["count"],
                        complete=checkpoint["complete"], parts=[])
        records = db.execute("SELECT source_row, payload FROM records ORDER BY source_row")
        imported = 0
        fields = sorted(set(source.fields.values()))
        while rows := list(islice(records, PAGE)):
            stream = io.StringIO(newline="")
            out = csv.DictWriter(stream, fieldnames=fields)
            out.writeheader()
            for source_row, payload in rows:
                values = json.loads(payload)
                if values.pop("_id") != source_row:
                    raise ValueError("Capture row id and payload id disagree")
                values["_id"] = source_row
                if dataset in ENTITIES:
                    values["_entity_type"] = ENTITIES[dataset]
                elif dataset == "amendment":
                    types = [str(values.get(f"AmenType{i}") or "").strip() for i in range(1, 9)]
                    values["_amendment_types"] = "; ".join(dict.fromkeys(value for value in types if value))
                out.writerow({field: values[field] for field in fields})
            block = stream.getvalue().encode()
            digest = hashlib.sha256(block).hexdigest()
            filename = f"{imported:09d}-{digest[:16]}.csv.gz"
            path = output / filename
            if not path.exists():
                temporary = output / (filename + ".partial")
                temporary.write_bytes(gzip.compress(block, mtime=0))
                temporary.replace(path)
            manifest["parts"].append(dict(file=filename, rows=len(rows), csv_sha256=digest,
                                           url=f"{source.url}&offset={imported}&limit={PAGE}"))
            imported += len(rows)
        if imported != manifest["imported_rows"]:
            raise ValueError("Capture checkpoint does not match the collected rows")
    receipt = output / "manifest.json"
    temporary = output / "manifest.json.partial"
    temporary.write_text(json.dumps(manifest, indent=2) + "\n")
    temporary.replace(receipt)
    return receipt


def main():
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("dataset", choices=(*ENTITIES, "amendment"))
    cmd.add_argument("capture", type=Path)
    cmd.add_argument("output", type=Path)
    opts = cmd.parse_args()
    print(prepare(opts.capture, opts.output, opts.dataset))


if __name__ == "__main__":
    main()
