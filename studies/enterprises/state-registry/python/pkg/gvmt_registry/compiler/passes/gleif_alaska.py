"""Reproduce the Alaska GLEIF match on pinned files without contacting a service."""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime
import hashlib
import io
import json
from pathlib import Path
import re
import zipfile
from zoneinfo import ZoneInfo


AUTHORITY = "RA000594"
JURISDICTION = "US-AK"
FIELDS = (
    "LEI", "Entity.LegalName", "Entity.RegistrationAuthority.RegistrationAuthorityID",
    "Entity.RegistrationAuthority.RegistrationAuthorityEntityID", "Entity.LegalJurisdiction",
    "Entity.EntityCreationDate", "Registration.RegistrationStatus", "Registration.ValidationSources",
)


def records(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def names(value):
    return re.sub(r"[^A-Z0-9]+", "", value.upper()) if value else ""


def publisher_rows(paths):
    result = {}
    for path in paths:
        for row in records(path):
            key = row["record_id"]
            if not key or key in result:
                raise ValueError("invalid or duplicate Alaska registry ID")
            if row["subject"] != "registry:AK:US-AK:registry:" + key:
                raise ValueError("invalid Alaska registry subject")
            result[key] = row
    if not result:
        raise ValueError("Alaska registry scope is empty")
    return result


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def scan(path, pin, registry):
    if path.stat().st_size != pin["compressed_bytes"] or digest(path) != pin["sha256"]:
        raise ValueError("unexpected GLEIF snapshot size or hash")
    counts = Counter()
    hits = defaultdict(list)
    with zipfile.ZipFile(path) as archive:
        member, = [name for name in archive.namelist() if name.endswith(".csv")]
        if member != pin["member"]:
            raise ValueError("unexpected GLEIF archive member")
        with archive.open(member) as stream:
            rows = csv.reader(io.TextIOWrapper(stream, encoding="utf-8-sig", newline=""))
            header = next(rows)
            i_lei, i_name, i_auth, i_id, i_juris, i_date, i_status, i_val = map(header.index, FIELDS)
            for locator, row in enumerate(rows, 2):
                counts["read"] += 1
                if row[i_auth] != AUTHORITY:
                    continue
                counts["alaska_authority"] += 1
                key = row[i_id].strip().upper()
                if key not in registry:
                    continue
                legal_name = names(row[i_name])
                if row[i_juris] != JURISDICTION:
                    agreement = "jurisdiction-conflict"
                elif legal_name and legal_name == names(registry[key]["registry_name"]):
                    agreement = "name-agrees"
                else:
                    agreement = "name-conflict"
                counts[agreement] += 1
                hits[key].append({
                    "lei": row[i_lei], "status": row[i_status], "validation": row[i_val],
                    "formation": row[i_date][:10], "agreement": agreement, "locator": locator,
                })
    if counts["read"] != pin["record_count"]:
        raise ValueError("unexpected GLEIF publisher row count")
    return hits, counts


def dated(value):
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def reconcile(hits, registry, joins, reviews, as_of):
    existing = {row["member"] for row in joins}
    canonical = {row["canonical"] for row in joins}
    prior_reviews = {(row["subject"], row["gate"]) for row in reviews}
    repeated_lei = Counter(row["lei"] for candidates in hits.values() for row in candidates)
    dispositions = Counter()
    for key, candidates in sorted(hits.items()):
        for row in candidates:
            lei = row["lei"]
            if (
                len(candidates) != 1 or repeated_lei[lei] != 1 or row["agreement"] != "name-agrees"
                or row["validation"] != "FULLY_CORROBORATED" or row["status"] not in {"ISSUED", "LAPSED"}
                or not re.fullmatch(r"[A-Z0-9]{20}", lei)
            ):
                dispositions["manual_review_required"] += 1
                continue
            subject = registry[key]["subject"]
            company = f"company:lei:{lei}"
            if subject in existing or company in canonical or (company, "identity") in prior_reviews or (company, "formation") in prior_reviews:
                dispositions["prior_identity_preserved"] += 1
                continue
            metadata = {"reference": "https://api.gleif.org/api/v1/lei-records/" + lei,
                        "as_of": as_of, "reviewer": "shadow-gleif-exact"}
            joins.append(dict(metadata, member=subject, canonical=company))
            reviews.append(dict(metadata, subject=company, gate="identity", status="verified"))
            existing.add(subject)
            canonical.add(company)
            dispositions["identity"] += 1
            dispositions["lapsed_lei_only" if row["status"] == "LAPSED" else "issued_lei"] += 1
            formed = row["formation"]
            if dated(formed) and formed == registry[key]["registry_reported_date"]:
                reviews.append(dict(metadata, subject=company, gate="formation", status="verified"))
                dispositions["formation"] += 1
    return dispositions


def write_new(path, rows):
    with path.open("x", encoding="utf-8") as stream:
        for row in rows:
            print(json.dumps(row, sort_keys=True), file=stream)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--pin", type=Path, required=True)
    parser.add_argument("--registry-shard", type=Path, action="append", required=True)
    parser.add_argument("--joins", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--private-out", type=Path, help="optional new private directory for reconciled audit inputs")
    args = parser.parse_args()
    with args.pin.open(encoding="utf-8") as stream:
        pin = json.load(stream)
    if sorted(map(digest, args.registry_shard)) != sorted(pin["registry_shard_sha256"]):
        raise ValueError("Alaska shard bytes do not match the pinned run")
    if digest(args.joins) != pin["base_joins_sha256"] or digest(args.reviews) != pin["base_reviews_sha256"]:
        raise ValueError("base audit review bytes do not match the pinned run")
    registry = publisher_rows(args.registry_shard)
    if len(registry) != pin["registry_records"]:
        raise ValueError("Alaska snapshot does not match pinned row count")
    as_of = datetime.fromisoformat(pin["publisher_revision_utc"]).astimezone(ZoneInfo("America/New_York")).date().isoformat()
    hits, counts = scan(args.snapshot, pin, registry)
    joins, reviews = (list(records(p)) for p in (args.joins, args.reviews))
    dispositions = reconcile(hits, registry, joins, reviews, as_of)
    if args.private_out is not None:
        args.private_out.mkdir(mode=0o700, parents=False, exist_ok=False)
        write_new(args.private_out / "joins.ndjson", joins)
        write_new(args.private_out / "reviews.ndjson", reviews)
    print(json.dumps({
        "as_of_et": as_of, "matching_registration_ids": len(hits),
        "ambiguous_registration_ids": sum(len(rows) > 1 for rows in hits.values()),
        "counts": counts, "dispositions": dispositions,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
