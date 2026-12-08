"""Stream a local Florida Sunbiz corporate capture into minimal private shards."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import date
import csv
import gzip
from hashlib import file_digest
import json
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryFile
import zipfile

FORMAT = "https://dos.sunbiz.org/data-definitions/cor.html"
DMS = "https://dos.fl.gov/sunbiz/other-services/data-downloads/"
FIELDS = ("document_number", "legal_name", "status", "filing_type", "formation_filing_date", "source_line")
MASTER = tuple(f"cordata{i}.txt" for i in range(10))
ID = re.compile(rb"[A-Z0-9]{6,12}\Z")
FLOOR = 4 * 1024**3


def date_field(raw, issues):
    if raw.strip() in (b"", b"00000000"):
        issues["missing_date"] += 1
        return ""
    if len(raw) == 8 and raw.isdigit():
        try:
            return date(int(raw[4:]), int(raw[:2]), int(raw[2:4])).isoformat()
        except ValueError:
            pass
    issues["invalid_date"] += 1
    return ""


def project(row, line, issues, status_counts, shard=None):
    row = row.rstrip(b"\r\n")
    if len(row) != 1440:
        issues["invalid_width"] += 1
        return None
    doc = row[:12].strip()
    name_bytes = row[12:204].strip()
    if not ID.fullmatch(doc) or not name_bytes or (shard is not None and doc[-1:] != shard):
        issues["bad_record_key_or_name"] += 1
        return None
    if any(b < 32 for b in name_bytes):
        issues["control_in_name"] += 1
        return None
    try:
        name = name_bytes.decode("ascii")
    except UnicodeDecodeError:
        issues["non_ascii_names"] += 1
        name = name_bytes.decode("cp1252", errors="replace")
    status = row[204:205]
    status_counts[status.decode("ascii") if status in (b"A", b"I") else "other"] += 1
    code = row[205:220].strip()
    return (doc.decode("ascii"), name, status.decode("ascii") if status in (b"A", b"I") else "",
            code.decode("ascii") if re.fullmatch(rb"[A-Z0-9]*", code) else "",
            date_field(row[472:480], issues), line)


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def project_stream(stream, output, shard, work):
    issues, statuses = Counter(), Counter()
    accepted = visited = 0
    with gzip.open(output, "xt", compresslevel=1, encoding="utf-8", newline="") as compressed:
        writer = csv.writer(compressed)
        writer.writerow(FIELDS)
        for visited, raw in enumerate(stream, 1):
            if visited % 100000 == 0 and shutil.disk_usage(work).free < FLOOR:
                raise OSError("insufficient free space; completed shards remain resumable")
            row = project(raw, visited, issues, statuses, shard)
            if row:
                writer.writerow(row)
                accepted += 1
    if not accepted:
        raise ValueError("no valid Sunbiz records")
    return {"visited": visited, "projected": accepted, "rejected": visited - accepted,
            "status_counts": dict(statuses), "issues": dict(issues)}


def task(args):
    source, member, work, pin = args
    stem = member or source.name
    output = work / f"{stem}.csv.gz"
    temp = work / f".{stem}.csv.gz.part"
    receipt = work / f"{stem}.receipt.json"
    if receipt.exists():
        saved = json.loads(receipt.read_text())
        if saved["source_sha256"] != pin or saved["output_sha256"] != digest(output):
            raise ValueError("saved shard does not match input or output bytes")
        return saved
    if shutil.disk_usage(work).free < FLOOR:
        raise OSError("insufficient free space; completed shards remain resumable")
    if member:
        with TemporaryFile() as errors:
            with subprocess.Popen(["unzip", "-p", str(source.resolve()), member], stdout=subprocess.PIPE, stderr=errors) as proc:
                try:
                    stats = project_stream(proc.stdout, temp, member[7:8].encode(), work)
                except BaseException:
                    proc.terminate()
                    raise
                if proc.wait():
                    raise ValueError("FL ZIP member CRC/decompression did not validate")
    else:
        with source.open("rb") as stream:
            stats = project_stream(stream, temp, None, work)
    output_hash = digest(temp)
    temp.replace(output)
    summary = {**stats, "source_sha256": pin, "output_sha256": output_hash, "member": stem,
               "source_family": "quarterly-master" if member else "daily-filings",
               "format": FORMAT}
    staged = work / f".{stem}.receipt.part"
    staged.write_text(json.dumps(summary, indent=2) + "\n")
    staged.replace(receipt)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2, choices=(1, 2, 3, 4))
    opts = parser.parse_args()
    source = opts.capture.resolve()
    opts.work.mkdir(parents=True, mode=0o700, exist_ok=True)
    if opts.work.stat().st_mode & 0o077:
        raise ValueError("output directory must be private")
    if zipfile.is_zipfile(source):
        with zipfile.ZipFile(source) as archive:
            names = archive.namelist()
            if len(names) != len(MASTER) or set(names) != set(MASTER):
                raise ValueError("not the documented ten-member Florida corporate master")
        members = MASTER
    else:
        if not re.fullmatch(r"\d{8}c\.txt", source.name):
            raise ValueError("not a named daily Florida corporate file")
        members = (None,)
    pin = digest(source)
    with ProcessPoolExecutor(opts.workers) as pool:
        for summary in pool.map(task, [(source, member, opts.work, pin) for member in members]):
            print(json.dumps(summary, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
