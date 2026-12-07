"""Command line tools for catalog, ingestion, evidence and migration."""

import argparse
import hashlib
import json
import os
from datetime import date
from pathlib import Path

from .api import STATES, get_adapter
from .ingest import ingest_api, ingest_csv, ingest_shards
from .models import Access, CorporateEvent, Relationship, codec
from .store import Store


def open_store(location):
    if location == "postgres-env":
        return Store.postgres(os.environ["GVMT_REGISTRY_DSN"])
    return Store.sqlite(location)


def load_claims(store, path):
    ledger = json.loads(Path(path).read_text())
    for owner, subject, kind, observed, percent, source, locator in ledger["claims"]:
        url = ledger["sources"][source]
        identity = hashlib.sha256(json.dumps([owner, subject, kind, observed, percent, url, locator]).encode()).hexdigest()
        store.add_relationship(
            Relationship(
                assertion_id=identity,
                owner_entity_key=owner,
                subject_entity_key=subject,
                relationship=kind,
                observed_on=date.fromisoformat(observed),
                percentage=percent,
                citation=url,
                locator=locator,
            )
        )
    return {"reviewed_claims": len(ledger["claims"])}


def load_events(store, path):
    archive = json.loads(Path(path).read_text())
    for e in archive["edges"]:
        key = hashlib.sha256(json.dumps(e, sort_keys=True).encode()).hexdigest()
        store.add_event(
            CorporateEvent(
                event_id=key,
                predecessor=f"GVMT:{e['source']}",
                successor=f"GVMT:{e['target']}",
                event_type=e["kind"],
                event_on=date.fromisoformat(e["date"]),
                citation=e["source_url"],
                description=e.get("notes", ""),
            )
        )
    return {"reviewed_events": len(archive["edges"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    show = sub.add_parser("catalog")
    show.add_argument("state", choices=STATES, nargs="?")
    for command in ("pull", "import-csv", "import-shards"):
        ingest = sub.add_parser(command)
        ingest.add_argument("state", choices=STATES)
        ingest.add_argument("source")
        ingest.add_argument("database")
        if command == "pull":
            ingest.add_argument("--page-size", type=int, default=10000)
            ingest.add_argument("--max-pages", type=int)
        else:
            ingest.add_argument("file")
    counts = sub.add_parser("counts")
    counts.add_argument("database")
    claims = sub.add_parser("import-claims")
    claims.add_argument("database")
    claims.add_argument("file")
    events = sub.add_parser("import-events")
    events.add_argument("database")
    events.add_argument("file")
    migrate = sub.add_parser("migrate")
    migrate.add_argument("source")
    migrate.add_argument("destination")
    args = parser.parse_args()
    if args.command == "catalog":
        result = [codec.unstructure(get_adapter(code).profile) for code in ([args.state] if args.state else STATES)]
    elif args.command == "migrate":
        if args.source == args.destination:
            parser.error("Source and destination must be different databases.")
        read, write = open_store(args.source), open_store(args.destination)
        try:
            result = read.migrate_to(write)
        finally:
            read.connection.close()
            write.connection.close()
    else:
        store = open_store(args.database)
        try:
            if args.command == "counts":
                result = store.counts()
            elif args.command == "import-claims":
                result = load_claims(store, args.file)
            elif args.command == "import-events":
                result = load_events(store, args.file)
            else:
                adapter = get_adapter(args.state)
                source = adapter.source(args.source)
                if args.command == "pull":
                    if source.access is not Access.API:
                        parser.error(f"{source.title}: see {source.citation} for {source.access} access.")
                    result = ingest_api(store, adapter, source, args.page_size, args.max_pages)
                elif args.command == "import-shards":
                    result = ingest_shards(store, adapter, source, args.file)
                else:
                    result = ingest_csv(store, adapter, source, args.file)
        finally:
            store.connection.close()
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
