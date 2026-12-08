"""Build a pinned BEA buyer-profile circle, with no live-network runtime dependency."""
import argparse
import csv
import math
import hashlib
import json
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

TABLE = "Use_Sector.xlsx"
YEAR = 2025
URL = "https://apps.bea.gov/industry/release/zip/SUPPLY-USE.zip"
WORKBOOK_HASH = "b7aa538ea0fed61ded03f926a0b373e409cc152a0e8a17e730ba4338190609bc"
VERSION = "bea-use-sector-2025-2026-09-30-v1"
ANCHOR = "11"
ROOT = Path(__file__).parent
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


def workbook_rows(archive):
    with ZipFile(archive) as bundle:
        raw = bundle.read(TABLE)
    if hashlib.sha256(raw).hexdigest() != WORKBOOK_HASH:
        raise ValueError("The BEA workbook changed. Pin and review a new vintage before rebuilding.")
    with ZipFile(BytesIO(raw)) as xlsx:
        book = ET.fromstring(xlsx.read("xl/workbook.xml"))
        tab = next(e for e in book.findall("m:sheets/m:sheet", NS) if e.get("name") == str(YEAR))
        relationship = next(value for key, value in tab.attrib.items() if key.endswith("}id"))
        rels = ET.fromstring(xlsx.read("xl/_rels/workbook.xml.rels"))
        target = next(e.get("Target") for e in rels if e.get("Id") == relationship)
        sheet = ET.fromstring(xlsx.read(target.lstrip("/") if target.startswith("/") else "xl/" + target))
        strings = [
            "".join(part.text or "" for part in member.findall(".//m:t", NS))
            for member in ET.fromstring(xlsx.read("xl/sharedStrings.xml"))
        ]
        for row in sheet.findall("m:sheetData/m:row", NS):
            result = {}
            for cell in row.findall("m:c", NS):
                key = cell.get("r").rstrip("0123456789")
                data = cell.findtext("m:v", "", NS)
                result[key] = strings[int(data)] if cell.get("t") == "s" else data
            yield int(row.get("r")), result


def buyer_profiles(archive):
    rows = dict(workbook_rows(archive))
    if rows[4]["A"] != str(YEAR) or "(Millions of dollars)" not in rows[2]["A"]:
        raise ValueError("Unexpected BEA workbook vintage or units")
    # Industry-column purchases plus household consumption and private investment.
    # No total columns, exports or signed inventory/adjustment entries.
    columns = [chr(code) for code in range(ord("C"), ord("Q") + 1)] + ["S", "T"]
    keys = [rows[6][col] for col in columns]
    sectors = keys[:15]
    names = {key: rows[7][column] for key, column in zip(keys, columns, strict=True)}
    profiles = {}
    for row in rows.values():
        code = row.get("A")
        if code not in sectors:
            continue
        def value(column):
            raw = row.get(column, "")
            return None if raw in {"", "..."} else int(raw)
        amounts = {key: value(column) for key, column in zip(keys, columns, strict=True)}
        if any(amount is not None and amount < 0 for amount in amounts.values()):
            raise ValueError(f"Negative demand in selected columns: {code}")
        total = sum(amount or 0 for amount in amounts.values())
        if not total:
            raise ValueError(f"Empty buyer profile: {code}")
        profiles[code] = {
            "name": row["B"],
            "buyers": {key: round((amount or 0) / total, 9) for key, amount in amounts.items()},
            "buyerAmountsMillionsUSD": amounts,
        }
    if set(profiles) != set(sectors):
        raise ValueError("Expected all 15 BEA industry groups")
    return profiles, names


def circular_order(profiles, anchor=ANCHOR):
    # Hellinger distance between share vectors, followed by deterministic 2-opt.
    coords = {
        code: [math.sqrt(x) for _, x in sorted(profile["buyers"].items())]
        for code, profile in profiles.items()
    }
    distances = {(a, b): round(math.dist(coords[a], coords[b]) / math.sqrt(2), 12)
                 for a in coords for b in coords}
    route, pending = [anchor], set(coords) - {anchor}
    while pending:
        nxt = min(pending, key=lambda code: (distances[route[-1], code], code))
        route.append(nxt)
        pending.remove(nxt)
    def score(path):
        return round(sum(distances[a, b] for a, b in zip(path, path[1:] + path[:1], strict=True)), 11)
    while True:
        base = score(route)
        candidates = [route[:i] + route[i:j][::-1] + route[j:]
                      for i in range(1, len(route) - 1) for j in range(i + 2, len(route) + 1)]
        winner = min(candidates, key=lambda path: (score(path), path), default=route)
        if score(winner) >= base:
            return min(route, route[:1] + route[:0:-1])
        route = winner


def classifications(path, profiles):
    companies = {}
    for line in csv.DictReader(path.open(newline="", encoding="utf-8")):
        if not line["source"].startswith("https://www.sec.gov/"):
            raise ValueError("Sector evidence requires a verified SEC filing")
        company = companies.setdefault(line["id"], [])
        record = {key: line[key] for key in ("from", "until", "source", "note") if line[key]}
        if line["sector"]:
            if line["sector"] not in profiles:
                raise ValueError(f"Unknown BEA sector {line['sector']}")
            record["sector"] = line["sector"]
        if line["segments"]:
            record["segments"] = json.loads(line["segments"])
        if line["reason"]:
            record["reason"] = line["reason"]
        company.append(record)
    for rows in companies.values():
        rows.sort(key=lambda item: item["from"])
        for i, row in enumerate(rows):
            if i and rows[i-1].get("until", "9999-12-31") > row["from"]:
                raise ValueError("Overlapping sector observations")
    return companies


def build(archive, company_file):
    profiles, names = buyer_profiles(archive)
    order = circular_order(profiles)
    for i, code in enumerate(order):
        profiles[code]["angle"] = round(math.tau * i / len(order), 12)
    return {
        "schema": 1, "version": VERSION, "anchor": ANCHOR, "order": order,
        "source": {
            "table": TABLE, "year": YEAR, "publication": "2026-09-30", "url": URL,
            "workbookSha256": WORKBOOK_HASH,
            "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
            "unit": "Millions of current US dollars",
            "scope": "Selected US intermediate purchases, household consumption, and private fixed investment",
        },
        "buyerLabels": names, "sectors": profiles, "companies": classifications(company_file, profiles),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bea_zip", type=Path)
    parser.add_argument("--companies", type=Path, default=ROOT / "company-sectors.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "sector-bearings.json")
    args = parser.parse_args()
    args.out.write_text(json.dumps(build(args.bea_zip, args.companies), indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
