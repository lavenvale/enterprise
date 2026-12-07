"""Import the complete agency-supplied Mississippi registry file, not the capped report."""

import argparse
import csv
import hashlib
import json
import tempfile
from contextlib import nullcontext
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.parse import urlsplit

from gvmt_registry import get_adapter
from gvmt_registry.ingest import ingest_csv
from gvmt_registry.store import Store

PUBLIC_REPORT_LIMIT = 300_000
FIELDS = {
    "business_id": {"businessid", "businessnumber"},
    "legal_name": {"businessname", "legalname"},
    "entity_type": {"profiletype", "entitytype"},
    "domicile": {"domiciletype", "domicile"},
    "status": {"status", "businessstatus"},
    "reported_formation_on": {"formationdate", "reportedformationon"},
}


def normalize(value):
    return "".join(char for char in value.casefold() if char.isalnum())


def file_sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def parse_date(value):
    if not value:
        return ""
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        return datetime.strptime(value, "%m/%d/%Y").date().isoformat()


def project(input_path, output_path):
    """Stream an explicitly typed projection without copying address or agent columns."""
    count = 0
    with (
        input_path.open(newline="", encoding="utf-8-sig") as raw,
        output_path.open("w", newline="", encoding="utf-8") as out,
    ):
        reader = csv.DictReader(raw)
        normalized = [normalize(name) for name in reader.fieldnames or ()]
        if not normalized or len(normalized) != len(set(normalized)):
            raise ValueError("Missing or ambiguous CSV headers.")
        fields = {}
        for canonical, accepted in FIELDS.items():
            matches = [column for column in reader.fieldnames if normalize(column) in accepted | {normalize(canonical)}]
            if len(matches) != 1:
                raise ValueError(f"Expected exactly one supported column for {canonical}.")
            fields[canonical] = matches[0]
        writer = csv.DictWriter(out, list(FIELDS), lineterminator="\n")
        writer.writeheader()
        for row in reader:
            if None in row or any(row[column] is None for column in fields.values()):
                raise ValueError(f"Malformed CSV near line {reader.line_num}.")
            clean = {canonical: row[column].strip() for canonical, column in fields.items()}
            if not clean["business_id"] or not clean["legal_name"]:
                raise ValueError(f"Missing business ID or legal name near line {reader.line_num}.")
            clean["reported_formation_on"] = parse_date(clean["reported_formation_on"])
            writer.writerow(clean)
            count += 1
    return count


def capture(input_path, output, expected_rows, agency_reference, snapshot, scope, resume_dir=None):
    """Stage a new ledger only after source-row, unique-key and SQLite checks agree."""
    if expected_rows <= PUBLIC_REPORT_LIMIT:
        raise ValueError("The capped public report is not a full statewide export.")
    reference = urlsplit(agency_reference)
    host = reference.hostname or ""
    if (
        reference.scheme != "https"
        or not (host == "sos.ms.gov" or host.endswith(".sos.ms.gov"))
        or reference.username is not None
        or reference.password is not None
        or reference.query
        or reference.fragment
    ):
        raise ValueError("Use a public, credential-free Mississippi SOS provenance URL.")
    if not scope.strip():
        raise ValueError("Record the exact coverage confirmed by the agency.")
    if output.exists():
        raise ValueError("Use a new snapshot directory.")
    original_sha = file_sha256(input_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    if resume_dir is not None:
        if output.resolve().is_relative_to(resume_dir.resolve()):
            raise ValueError("Choose a staging directory separate from the final snapshot.")
        resume_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        if resume_dir.stat().st_dev != output.parent.stat().st_dev:
            raise ValueError("Resume directory and output must be on the same filesystem.")
    context = tempfile.TemporaryDirectory(dir=output.parent) if resume_dir is None else nullcontext(resume_dir)
    with context as temporary:
        work = Path(temporary)
        stage = work / "capture"
        projected = work / "projected.csv"
        state = work / "projection.json"
        identity = {
            "version": 1,
            "input_sha256": original_sha,
            "agency_expected_rows": expected_rows,
            "agency_reference": agency_reference,
            "snapshot_date": snapshot.isoformat(),
            "agency_scope": scope,
        }
        if state.exists():
            existing = json.loads(state.read_text(encoding="utf-8"))
            if any(existing.get(key) != value for key, value in identity.items()):
                raise ValueError("The resume directory belongs to a different Mississippi capture.")
            if file_sha256(projected) != existing["projected_sha256"]:
                raise ValueError("The staged Mississippi projection is not intact.")
        else:
            temp_projection = work / "projected.tmp"
            seen = project(input_path, temp_projection)
            if seen != expected_rows or file_sha256(input_path) != original_sha:
                raise ValueError(f"Input changed or disagrees with the agency's count: {seen}/{expected_rows}.")
            temp_projection.replace(projected)
            temp_receipt = work / "projection.tmp"
            temp_receipt.write_text(
                json.dumps({**identity, "projected_sha256": file_sha256(projected)}) + "\n",
                encoding="utf-8",
            )
            temp_receipt.replace(state)
        stage.mkdir(mode=0o700, exist_ok=True)
        adapter = get_adapter("MS")
        with_db = Store.sqlite(stage / "registry.sqlite")
        try:
            checkpoint = ingest_csv(with_db, adapter, adapter.source("official-full"), projected)
            count = with_db.counts()["registry_record"]
            if (
                not checkpoint["done"]
                or checkpoint["accepted"] != expected_rows
                or checkpoint["rejected"] != 0
                or count != expected_rows
                or with_db.execute("PRAGMA quick_check").fetchone()[0] != "ok"
            ):
                raise ValueError(f"Registry ID, import, or SQLite verification failed: {count}/{expected_rows}.")
        finally:
            with_db.connection.close()
        (stage / "evidence.json").write_text(
            json.dumps(
                {
                    "state": "MS",
                    "source": "official-full",
                    "agency_reference": agency_reference,
                    "snapshot_date": snapshot.isoformat(),
                    "verified_at_utc": datetime.now(UTC).isoformat(),
                    "agency_scope": scope,
                    "agency_expected_rows": expected_rows,
                    "normalized_rows": count,
                    "sqlite_sha256": file_sha256(stage / "registry.sqlite"),
                    "input_sha256": original_sha,
                    "projected_sha256": file_sha256(projected),
                    "import_receipt": checkpoint,
                    "accounting": "Replaces the reviewed-day Mississippi sample when counting statewide coverage.",
                },
                indent=2,
            )
            + "\n"
        )
        stage.rename(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("agency_csv", type=Path)
    parser.add_argument("output_directory", type=Path)
    parser.add_argument("--expected-rows", required=True, type=int, help="Count independently confirmed by Mississippi Business Services")
    parser.add_argument("--agency-reference", required=True)
    parser.add_argument("--snapshot", required=True, type=date.fromisoformat)
    parser.add_argument("--scope", required=True, help="Coverage expressly confirmed by the agency, e.g. all status classes")
    parser.add_argument("--resume-dir", type=Path, help="Private persistent staging for a resumable import")
    args = parser.parse_args()
    capture(args.agency_csv, args.output_directory, args.expected_rows, args.agency_reference, args.snapshot, args.scope, args.resume_dir)


if __name__ == "__main__":
    main()
