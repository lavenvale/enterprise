"""Check and normalize Yale's Old NYSE Project 2021 monthly price snapshot."""

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from decimal import Decimal, InvalidOperation
from pathlib import Path

SOURCE = "https://som.yale.edu/sites/default/files/2022-02/nyse-monthly-price-1815-1925-updated-2021-09-04-with-labels.csv"
SHA256 = "6abd5ff91733fb607c6fde687e127cb19b1991675c72759b2fe25a64b2294aeb"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def verify(path, output=None):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("Not the pinned 2021 Yale snapshot")
    header, *rows = list(csv.reader(raw.decode("utf-8-sig").splitlines()))
    if [row[0] for row in rows[:5]] != ["Company", "Unique.number", "Industry", "Class", "Type"]:
        raise ValueError("Unexpected matrix metadata")
    name, cls = rows[0], rows[3]
    counts = Counter()
    periods = []
    observations = []
    for row in rows[5:]:
        if len(row) != len(header) or not re.fullmatch(r"[A-Z][a-z]{2}-\d{2,4}", row[0]):
            raise ValueError("Malformed price row")
        # Resolve reduced year strings using the consecutive monthly calendar.
        month, year = row[0].split("-")
        expected_y, expected_m = divmod(1815 * 12 + len(periods), 12)
        if month != MONTHS[expected_m] or (int(year) != (expected_y if len(year) == 4 else expected_y % 100)):
            raise ValueError("Price periods are not consecutive")
        date = f"{expected_y:04}-{expected_m + 1:02}"
        periods.append(date)
        for index, token in enumerate(row[1:], 1):
            if token.strip() in {"", "NA"}:
                continue
            try:
                price = Decimal(token)
            except InvalidOperation as error:
                raise ValueError(f"Nonprice {token!r} in {date}, {header[index]}") from error
            if not price.is_finite() or price <= 0:
                raise ValueError("Unexpected nonpositive/invalid price")
            label = cls[index].strip() or "unlabeled"
            counts[label] += 1
            if output:
                observations.append((date, header[index], name[index], label, str(price)))
    if output:
        with output.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(["month", "yale_security_id", "printed_name", "source_class", "quoted_price"])
            writer.writerows(observations)
    return {
        "source": SOURCE,
        "sha256": SHA256,
        "bytes": len(raw),
        "months": len(periods),
        "from_month": periods[0],
        "to_month": periods[-1],
        "security_columns": len(header) - 1,
        "observations": sum(counts.values()),
        "source_class_counts": dict(counts),
        "frequency": "monthly",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="Downloaded original Yale price matrix")
    parser.add_argument("--local-output", type=Path, help="Optional normalized local output; check reuse rights before redistribution")
    args = parser.parse_args()
    print(json.dumps(verify(args.file, args.local_output), indent=2, sort_keys=True))
