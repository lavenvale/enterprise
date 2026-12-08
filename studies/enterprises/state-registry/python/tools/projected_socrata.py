#!/usr/bin/env python3
"""Import state-published corporate records using projected SODA2 pages.

Files include only allow-listed business fields. A snapshot receipt is
complete only on matching source-version headers and the expected row count.
"""

import argparse
import csv
import gzip
import hashlib
import io
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener

from gvmt_registry.retry import retry_at
from gvmt_registry.supervise import publisher_lease, read_host_hold, save_host_hold
from gvmt_registry.transport import NoRedirect

SOURCES = {
    "DE-active-licenses": (
        "https://data.delaware.gov",
        "5zy2-grhr",
        ":id AS publisher_row_id,business_name,trade_name,category,current_license_valid_from,current_license_valid_to,license_number",
        ":id",
        "Current Division of Revenue business licenses; not corporate registry or ownership",
    ),
    "CT-master": (
        "https://data.ct.gov",
        "n7gp-d28j",
        "id,name,business_type,status,sub_status,accountnumber,citizenship,date_registration,dissolution_date,state_or_territory_formation",
        "id,:id",
        "Registry legal entity snapshot, active and inactive",
    ),
    "NY-active": (
        "https://data.ny.gov",
        "n9v6-gdp6",
        "dos_id,current_entity_name,entity_type,jurisdiction,initial_dos_filing_date",
        "dos_id,:id",
        "Registry legal entity snapshot, active only",
    ),
    "NY-filings": (
        "https://data.ny.gov",
        "63wc-4exh",
        "corpid_num,film_num,date_filed,eff_date,dis_eff_date,for_inc_date,entitytype,documenttype,corp_name,juris",
        "film_num,corpid_num,:id",
        "Electronic filing index; does not contain filing images",
    ),
    "PA-active": (
        "https://data.pa.gov",
        "3urc-uaba",
        "filing_number,business_name,typeofbusinessregistration,shortcountyname",
        "filing_number,:id",
        "Distinct active registration listing; status can lag",
    ),
}


def fetch(url):
    with build_opener(NoRedirect).open(
        Request(url, headers={"User-Agent": "Lavenvale registry research/1.0"}),
        timeout=35,
    ) as response:
        return response.read(), response.headers.get("x-soda2-truth-last-modified")


def download(source, root, limit, max_pages):
    host = urlsplit(SOURCES[source][0]).hostname
    with publisher_lease(root, host):
        until = read_host_hold(root, host)
        if until and datetime.fromisoformat(until) > datetime.now(UTC):
            raise RuntimeError(f"Publisher cooldown until {until}; no requests made.")
        try:
            return _download(source, root, limit, max_pages)
        except (HTTPError, TimeoutError, URLError) as exc:
            if isinstance(exc, HTTPError) and exc.code not in (429, 500, 502, 503, 504):
                raise
            until = retry_at(exc, datetime.now(UTC), 1).isoformat()
            save_host_hold(root, host, until)
            raise RuntimeError(f"Publisher deferred until {until}; resume with the same output.") from exc


def _download(source, root, limit, max_pages):
    host, identifier, fields, sort, coverage = SOURCES[source]
    meta, _ = fetch(f"{host}/api/views/{identifier}.json")
    endpoint = f"{host}/resource/{identifier}"
    raw_count, version = fetch(endpoint + ".json?" + urlencode({"$select": "count(*)"}))
    if not version:
        raise RuntimeError("No source-version header; cannot verify a stable snapshot")
    expected = int(json.loads(raw_count)[0]["count"])
    directory = root / source
    directory.mkdir(exist_ok=True, parents=True)
    index = directory / "receipt.json"
    receipt = {
        "source": source,
        "dataset": f"{host}/d/{identifier}",
        "label": json.loads(meta)["name"],
        "coverage": coverage,
        "version": version,
        "expected_rows": expected,
        "fields": [part.rsplit(" AS ", 1)[-1] for part in fields.split(",")],
        "parts": [],
        "imported_rows": 0,
        "complete": False,
    }
    identity = [k for k in receipt if k not in ("parts", "imported_rows", "complete")]
    if index.exists():
        previous = json.loads(index.read_text())
        if any(previous.get(k) != receipt[k] for k in identity):
            raise RuntimeError("Source version/metadata changed; start a new snapshot directory")
        receipt = previous

    def save():
        return index.write_text(json.dumps(receipt, indent=2) + "\n")

    save()
    for i in range(max_pages or expected or 1):
        offset = receipt["imported_rows"]
        if offset == expected:
            receipt["complete"] = True
            save()
            return
        url = endpoint + ".csv?" + urlencode({"$select": fields, "$order": sort, "$limit": limit, "$offset": offset})
        body, got = fetch(url)
        if got != version:
            raise RuntimeError(f"Source changed mid-import from {version} to {got}")
        reader = csv.reader(io.StringIO(body.decode("utf-8-sig"), newline=""))
        if next(reader, None) != receipt["fields"]:
            raise RuntimeError("Unexpected field projection")
        count = sum(1 for row in reader if row)
        if not count or offset + count > expected:
            raise RuntimeError("Unexpected page count")
        part = directory / f"offset-{offset:09d}.csv.gz"
        part.write_bytes(gzip.compress(body, mtime=0))
        receipt["parts"].append(
            {
                "url": url,
                "rows": count,
                "file": part.name,
                "csv_sha256": hashlib.sha256(body).hexdigest(),
            }
        )
        receipt["imported_rows"] += count
        receipt["complete"] = receipt["imported_rows"] == expected
        save()
        print(f"{source} {receipt['imported_rows']}/{expected}", flush=True)
        time.sleep(1.1)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source", choices=sorted(SOURCES))
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--limit", type=int, default=25000, choices=range(1, 50001), metavar="1–50000")
    p.add_argument("--max-pages", type=int, default=1, help="0 keeps draining until complete")
    a = p.parse_args()
    download(a.source, a.output, a.limit, a.max_pages)


if __name__ == "__main__":
    main()
