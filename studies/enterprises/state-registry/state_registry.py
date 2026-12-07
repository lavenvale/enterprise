"""Normalize bounded government registry API samples without inferring owners."""

import argparse
import hashlib
import json
import re
import urllib.parse
import urllib.request
from datetime import UTC, date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATALOG = json.loads((HERE / "states.json").read_text())["states"]
ADAPTERS = {
    "CT": ("data.ct.gov", "ah3s-bes7", "account,name,filing_date,effective_date,type,filing_type", "name"),
    "NY": ("data.ny.gov", "n9v6-gdp6", "dos_id,current_entity_name,entity_type,jurisdiction,initial_dos_filing_date", "dos_id"),
    "OR": ("data.oregon.gov", "tckn-sxa6", "registry_number,business_name,entity_type,jurisdiction,registry_date", "registry_number"),
    "CO": ("data.colorado.gov", "casm-dbbj", "transactionid,entityid,historydes,receiveddate,effectivedate", "transactionid"),
}


def day(value):
    if not value:
        return None
    return date.fromisoformat(value[:10]).isoformat()


def normalize(state, row):
    """Keep entity identifiers and dates; discard agents, people, and addresses."""
    if state == "CT":
        if not row.get("account") or not row.get("name"):
            return None
        return {
            "record_kind": "filing_index_event",
            "state": state,
            "entity_id": f"US-CT:account:{row['account']}",
            "filing_id": row["name"],
            "filing_type": row.get("filing_type"),
            "filing_category": row.get("type"),
            "filed_on": day(row.get("filing_date")),
            "effective_on": day(row.get("effective_date")),
        }
    if state == "CO":
        if not row.get("entityid") or not row.get("transactionid"):
            return None
        return {
            "record_kind": "filing_index_event",
            "state": state,
            "entity_id": f"US-CO:{row['entityid']}",
            "filing_id": row["transactionid"],
            "filing_type": row.get("historydes"),
            "received_on": day(row.get("receiveddate")),
            "effective_on": day(row.get("effectivedate")),
        }
    if state == "NY":
        identity, name, filed = "dos_id", "current_entity_name", "initial_dos_filing_date"
    elif state == "OR":
        identity, name, filed = "registry_number", "business_name", "registry_date"
    else:
        raise ValueError(f"No normalizer for {state}")
    if not row.get(identity):
        return None
    return {
        "record_kind": "active_registry_snapshot",
        "state": state,
        "entity_id": f"US-{state}:{row[identity]}",
        "legal_name": row.get(name),
        "entity_type": row.get("entity_type"),
        "declared_jurisdiction": row.get("jurisdiction"),
        "registry_filed_on": day(row.get(filed)),
    }


def request_url(state, limit, entity):
    host, dataset, select, order = ADAPTERS[state]
    if not 1 <= limit <= 1000:
        raise ValueError("Sample limit must be 1–1000")
    query = {"$select": select, "$order": order, "$limit": limit}
    if entity:
        pattern = r"[A-Za-z0-9]{15,18}" if state == "CT" else r"[0-9]{1,20}"
        if not re.fullmatch(pattern, entity):
            raise ValueError("Invalid state entity identifier")
        identity = {"CO": "entityid", "CT": "account"}.get(state, order)
        query["$where"] = f"{identity} = '{entity}'"
    if state == "OR":
        query["$group"] = select
    return f"https://{host}/resource/{dataset}.json?{urllib.parse.urlencode(query)}"


def pull(state, limit, entity):
    url = request_url(state, limit, entity)
    request = urllib.request.Request(
        url, headers={"User-Agent": "Lavenvale public registry research sample/1.0", "Accept": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=35) as response:
        # Only configured government data hosts.
        final = urllib.parse.urlsplit(response.geturl())
        if final.scheme != "https" or final.hostname != ADAPTERS[state][0]:
            raise ValueError("Unexpected registry response origin")
        payload = response.read(8_000_001)
    if len(payload) > 8_000_000:
        raise ValueError("Registry response exceeds sample size cap")
    rows = json.loads(payload)
    if not isinstance(rows, list):
        raise ValueError("Expected a list of registry records")
    normalized = [item for row in rows if (item := normalize(state, row))]
    ids = {json.dumps(record, sort_keys=True): record for record in normalized}
    return {
        "state": state,
        "source": CATALOG[state]["official_source"],
        "api_request": url,
        "fetched_at": datetime.now(UTC).isoformat(),
        "response_sha256": hashlib.sha256(payload).hexdigest(),
        "coverage": CATALOG[state]["coverage"],
        "source_rows": len(rows),
        "records": list(ids.values()),
        "ownership_edges": [],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", nargs="?", choices=sorted(CATALOG))
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--entity")
    parser.add_argument("--catalog", action="store_true")
    args = parser.parse_args()
    if args.catalog:
        result = CATALOG
    elif args.state is None:
        parser.error("choose a state or pass --catalog")
    elif args.state not in ADAPTERS:
        print(json.dumps(CATALOG[args.state], indent=2))
        return 3
    else:
        result = pull(args.state, args.limit, args.entity)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
