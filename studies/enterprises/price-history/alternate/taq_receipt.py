"""Count official NYSE TAQ sample prices without copying exchange rows."""

import argparse
import hashlib
import json
import re
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

BASE = "https://ftp.nyse.com/Historical%20Data%20Samples/TAQ%20CLOSING%20PRICES/"


def sample_receipt(directory):
    files, union, by_venue = [], defaultdict(set), set()
    for f in sorted(directory.glob("EQY_US_*_SUM_CLOSE_*.txt")):
        match = re.fullmatch(r"EQY_US_(.+)_SUM_CLOSE_(\d{8})\.txt", f.name)
        if not match:
            continue
        venue, day = match.groups()
        expected = datetime.strptime(day, "%Y%m%d")
        dated = expected.strftime("%m/%d/%Y")
        iso = expected.date().isoformat()
        raw = f.read_bytes()
        rows, positive, strict, full_ohlc, rejects = 0, 0, 0, 0, 0
        unique = set()
        for line in raw.decode("utf-8-sig").splitlines():
            parts = line.split("|")
            if len(parts) != 14:
                rejects += 1
                continue
            rows += 1
            if Decimal(parts[5]) <= 0:
                continue
            positive += 1
            if parts[8] != dated or Decimal(parts[7]) <= 0 or not parts[1].strip():
                continue
            strict += 1
            unique.add(parts[1])
            if min(Decimal(x) for x in parts[2:6]) > 0:
                full_ohlc += 1
        union[iso].update(unique)
        by_venue.update((iso, venue, s) for s in unique)
        files.append(
            dict(
                url=BASE + f.name,
                date=iso,
                venue=venue,
                bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest(),
                format_rows=rows,
                nondata_or_malformed=rejects,
                positive_last_rows=positive,
                same_date_positive_last_and_volume_rows=strict,
                full_positive_ohlc_rows=full_ohlc,
                distinct_accepted_identifiers=len(unique),
            )
        )
    if len(files) != 10:
        raise ValueError("Expected all ten official published TXT sample files")
    return dict(
        files=files,
        venue_security_days=len(by_venue),
        distinct_security_days=sum(map(len, union.values())),
        distinct_identifiers_by_sample_date={d: len(v) for d, v in sorted(union.items())},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(sample_receipt(args.directory), indent=2, sort_keys=True))
