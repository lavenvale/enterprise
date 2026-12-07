#!/usr/bin/env python3
"""Join the existing fiscal-window SEC SIC observation by CIK; never infer NAICS."""

import argparse
import csv
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

from build_seed import dump


def run(directory, upstream):
    with gzip.open(directory / "cik-roster.csv.gz", "rt", newline="") as f:
        seed = {r["cik"] for r in csv.DictReader(f)}
    with gzip.open(upstream, "rt", newline="") as f:
        rows = {r["cik"]: r for r in csv.DictReader(f)}
    with (directory / "sec-sic.csv").open(newline="") as f:
        sic = {r["sec_sic"] for r in csv.DictReader(f)}
    confirmed = []
    flags = Counter()
    for c in sorted(seed):
        r = rows.get(c)
        if r is None:
            flags["no_fiscal_window_observation"] += 1
            continue
        code = r["sic"].zfill(4)
        status = "documented_sec_sic" if code in sic else "code_not_in_sec_dictionary"
        flags[status] += 1
        confirmed.append((c, code, r["filed"], r["filing_url"], status))
    dump(directory, "sic-observations.csv.gz", ("cik", "sec_sic", "reported_date", "filing_url", "status"), confirmed)
    counts = Counter(r[1] for r in confirmed if r[-1] == "documented_sec_sic")
    dump(directory, "sic-coverage.csv", ("sec_sic", "seed_ciks"), sorted(counts.items()))
    with upstream.open("rb") as f:
        receipt = {
            "source_repository_path": "studies/enterprises/clusters/sec-issuer-observations.csv.gz",
            "source_sha256": hashlib.file_digest(f, "sha256").hexdigest(),
            "seed_ciks": len(seed),
            "sec_sic_codes_observed": len(counts),
            "status_counts": dict(flags),
            "naics_assignment_performed": False,
        }
    (directory / "sic-coverage.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    print(receipt)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "cluster_observations",
        type=Path,
        nargs="?",
        default=Path(__file__).resolve().parents[1] / "clusters/sec-issuer-observations.csv.gz",
    )
    p.add_argument("--out", type=Path, default=Path(__file__).parent)
    a = p.parse_args()
    run(a.out, a.cluster_observations)
