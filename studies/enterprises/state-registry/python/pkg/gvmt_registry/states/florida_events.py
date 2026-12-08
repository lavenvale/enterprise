"""Stream the official Florida corporate events archive into private minimized shards."""

import argparse
from collections import Counter
from datetime import date
import csv
import gzip
from hashlib import file_digest
import json
from pathlib import Path
import re
import shutil
import zipfile

FORMAT = "https://dos.sunbiz.org/data-definitions/cor.html"
FLOOR = 4 * 1024**3
MEMBER = "corevt.txt"
FIELDS = ("document_number", "event_sequence", "event_code", "effective_on", "filed_on", "conversion_merger_number", "source_line")
ID = re.compile(rb"[A-Z0-9]{6,12}\Z")
CODE = re.compile(rb"[A-Z0-9 _/&.-]{1,20}\Z")


def date_field(raw, issues, field):
    if raw.strip() in (b"", b"00000000"):
        issues["missing_" + field] += 1
        return ""
    if len(raw) == 8 and raw.isdigit():
        try:
            return date(int(raw[4:]), int(raw[:2]), int(raw[2:4])).isoformat()
        except ValueError:
            pass
    issues["invalid_" + field] += 1
    return ""


def project(raw, line, issues, codes):
    record = raw.rstrip(b"\r\n")
    if len(record) != 662:
        issues["invalid_width"] += 1
        return None
    document, sequence, code = (record[a:b].strip() for a, b in ((0, 12), (12, 17), (17, 37)))
    if not ID.fullmatch(document) or not sequence.isdigit() or not CODE.fullmatch(code):
        issues["missing_or_invalid_key"] += 1
        return None
    effective = date_field(record[77:85], issues, "effective_date")
    filed = date_field(record[85:93], issues, "filed_date")
    related = record[198:210].strip()
    if related and not ID.fullmatch(related):
        issues["invalid_conversion_merger_number"] += 1
        related = b""
    label = code.decode("ascii")
    codes[label] += 1
    return (document.decode("ascii"), sequence.decode("ascii"), label, effective, filed, related.decode("ascii"), line)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--work", type=Path, required=True)
    args = parser.parse_args()
    if shutil.disk_usage(args.work.parent).free < FLOOR:
        raise OSError("insufficient free disk space")
    with args.capture.open("rb") as file:
        pin = file_digest(file, "sha256").hexdigest()
    if pin != args.sha256:
        raise ValueError("unexpected event archive digest")
    args.work.mkdir(mode=0o700)
    issues, codes = Counter(), Counter()
    count, visited = 0, 0
    stage = args.work / "events.csv.gz.part"
    with zipfile.ZipFile(args.capture) as archive:
        if archive.namelist() != [MEMBER]:
            raise ValueError("unexpected corporate event ZIP member")
        info = archive.getinfo(MEMBER)
        with archive.open(info) as stream, gzip.open(stage, "xt", encoding="utf-8", newline="", compresslevel=1) as compressed:
            writer = csv.writer(compressed)
            writer.writerow(FIELDS)
            for visited, raw in enumerate(stream, 1):
                if visited % 250000 == 0 and shutil.disk_usage(args.work).free < FLOOR:
                    raise OSError("disk reserve reached while streaming")
                record = project(raw, visited, issues, codes)
                if record is not None:
                    writer.writerow(record)
                    count += 1
    if not count:
        raise ValueError("no valid event records")
    with stage.open("rb") as stream:
        output = file_digest(stream, "sha256").hexdigest()
    stage.rename(args.work / "events.csv.gz")
    result = {"source": "https://dos.fl.gov/sunbiz/other-services/data-downloads/quarterly-data/",
              "format": FORMAT, "scope": "Florida quarterly corporate event rows, not distinct companies",
              "archive_sha256": pin, "archive_bytes": args.capture.stat().st_size, "member": MEMBER,
              "member_crc32": f"{info.CRC:08x}", "member_bytes": info.file_size, "rows_read": visited,
              "rows_projected": count, "rows_withheld": visited-count, "issues": dict(issues),
              "event_code_counts": dict(sorted(codes.items())), "private_gzip_sha256": output}
    (args.work / "events-receipt.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
