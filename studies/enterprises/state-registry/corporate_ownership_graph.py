"""Traverse reviewed corporate filing observations without inventing continuous ownership."""

import argparse
import json
from collections import defaultdict, deque
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

FIELDS = ("owner", "entity", "relationship", "observed_on", "percent", "source_id", "locator")
KINDS = {"member", "control", "subsidiary", "wholly_owned_subsidiary", "indirect_wholly_owned_subsidiary"}


def expand(ledger, roots, on=None):
    entities, sources = ledger["entities"], ledger["sources"]
    near = defaultdict(list)
    seen = set()
    if on:
        date.fromisoformat(on)
    for raw in ledger["claims"]:
        edge = dict(zip(FIELDS, raw, strict=True))
        owner, entity, kind, observed, percent, source_id, locator = raw
        date.fromisoformat(observed)
        url = urlsplit(sources[source_id])
        if (
            owner == entity
            or not {owner, entity} <= entities.keys()
            or kind not in KINDS
            or url.scheme != "https"
            or not url.hostname
            or not locator
            or (percent is not None and (not isinstance(percent, int | float) or not 0 <= percent <= 100))
        ):
            raise ValueError(f"Invalid reviewed observation: {raw}")
        # Exact date mode excludes earlier observations unless dated again.
        if on and observed != on:
            continue
        key = tuple(raw)
        if key in seen:
            continue
        seen.add(key)
        edge["source_url"] = sources[source_id]
        near[owner].append(edge)
        near[entity].append(edge)
    queue, visited, emitted = deque(roots), set(), {}
    while queue:
        node = queue.popleft()
        if node in visited:
            continue
        if node not in entities:
            raise ValueError(f"Unknown root: {node}")
        visited.add(node)
        for edge in near[node]:
            key = tuple(edge[field] for field in FIELDS)
            emitted[key] = edge
            queue.extend((edge["owner"], edge["entity"]))
    return {
        "mode": "observed_on" if on else "historical_observations_not_contemporaneous",
        "entities": {key: entities[key] for key in sorted(visited)},
        "observations": sorted(emitted.values(), key=lambda item: (item["observed_on"], item["owner"], item["entity"])),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--on")
    parser.add_argument("--root", action="append")
    parser.add_argument("--ledger", type=Path, default=Path(__file__).with_name("ownership.json"))
    args = parser.parse_args()
    ledger = json.loads(args.ledger.read_text())
    print(json.dumps(expand(ledger, args.root or ledger["roots"], args.on), indent=2))


if __name__ == "__main__":
    main()
