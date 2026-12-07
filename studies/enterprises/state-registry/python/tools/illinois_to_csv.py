"""Project corporate and LLC official snapshots to entity rows and survivor candidates."""

import csv
import gzip
import hashlib
import json
import sqlite3
import zipfile
from collections import Counter
from pathlib import Path

BASE = "https://apps.ilsos.gov/data/bs/"
COLUMNS = (
    "entity_id",
    "legal_name",
    "jurisdiction_code",
    "type_code",
    "status_code",
    "initial_qualification_date",
    "status_transaction_date",
    "survivor_candidate_id",
)
STATS = {}


def contents(path):
    with zipfile.ZipFile(path) as z:
        (inner,) = z.namelist()
        with z.open(inner) as f:
            header = f.readline().decode("ascii").strip()
            assert header.startswith("RUN DATE="), header
            STATS[path]["run_date"] = header[9:17]
            emitted = 0
            sealed = False
            for line in f:
                line = line.rstrip(b"\r\n")
                if line.startswith(b"END OF FILE RECORD COUNT="):
                    total = int(line.split(b"=", 1)[1])
                    assert total == emitted, (total, emitted)
                    sealed = True
                elif line:
                    assert not sealed
                    emitted += 1
                    yield line
            assert sealed, path


def date(val):
    return val.decode() if len(val) == 8 and val.isdigit() and val != b"00000000" else ""


def entities(prefix, variant):
    namezip, masterzip = f"{prefix}nam.zip", f"{prefix}mst.zip"
    for fn in (namezip, masterzip):
        with open(fn, "rb") as f:
            STATS[fn] = {
                "source": BASE + fn,
                "sha256": hashlib.file_digest(f, "sha256").hexdigest(),
            }
    conn = sqlite3.connect("")
    conn.execute("create table names(id blob primary key, name text) without rowid")
    conn.executemany(
        "insert into names values (?, ?)",
        ((row[:8], row[8:].decode("cp1252", errors="replace").strip()) for row in contents(namezip)),
    )
    names_count = conn.execute("select count(*) from names").fetchone()[0]
    total, missing, candidate = 0, 0, 0
    last_id = None
    statuses = Counter()
    with gzip.open(f"il-{variant}-registry.csv.gz", "wt", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=COLUMNS)
        writer.writeheader()
        for row in contents(masterzip):
            ident = row[:8]
            assert len(ident) == 8 and ident.isdigit(), ident
            assert last_id is None or ident > last_id, (ident, last_id)
            last_id = ident
            name = conn.execute("select name from names where id=?", (ident,)).fetchone()
            total += 1
            missing += int(not name)
            if variant == "corporation":
                kind, status, jur, start, changed = (
                    row[31:32],
                    row[29:31],
                    row[24:26],
                    row[8:16],
                    row[32:40],
                )
                # Official master schema: qualifying corporate status 09 + transaction literal and file number.
                surviving = row[134:142] if status == b"09" and row[100:124].startswith(b"MERGED OR CONSOLIDATED") else b""
            else:
                kind, status, jur, start, changed = (
                    b"LLC",
                    row[14:16],
                    row[41:43],
                    row[24:32],
                    row[16:24],
                )
                surviving = b""
            status = status.decode("ascii", errors="replace")
            statuses[status] += 1
            survivor_id = (
                ("US-IL:corporation:" + surviving.decode())
                if len(surviving) == 8 and surviving.isdigit() and surviving not in (ident, b"00000000")
                else ""
            )
            candidate += bool(survivor_id)
            writer.writerow(
                dict(
                    zip(
                        COLUMNS,
                        (
                            "US-IL:" + variant + ":" + ident.decode(),
                            name[0] if name else "",
                            jur.decode("ascii", errors="replace").strip(),
                            kind.decode("ascii", errors="replace").strip(),
                            status,
                            date(start),
                            date(changed),
                            survivor_id,
                        ),
                    )
                )
            )
    assert total == names_count and not missing, (total, names_count, missing)
    assert STATS[namezip]["run_date"] == STATS[masterzip]["run_date"]
    return {
        "master_rows": total,
        "named_rows": names_count,
        "status_codes": dict(sorted(statuses.items())),
        "survivor_candidate_ids": candidate,
    }


def main():
    result = {
        "state": "IL",
        "source": "https://www.ilsos.gov/data/bus-serv-home.html",
        "complete_for_four_downloads": True,
        "data": {variant: entities(prefix, variant) for prefix, variant in [("cdxall", "corporation"), ("llcall", "llc")]},
        "files": STATS,
        "columns": COLUMNS,
        "government_schema": {
            "corporations": "https://www.ilsos.gov/content/dam/data/bs/proc_corp_data.pdf",
            "llcs": "https://www.ilsos.gov/content/dam/data/bs/proc_llc_data.pdf",
        },
        "notes": "This is entity and status coverage from master/name feeds. Candidate surplus/survivor numbers are not ownership and require legal continuity validation.",
    }
    Path("illinois.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
