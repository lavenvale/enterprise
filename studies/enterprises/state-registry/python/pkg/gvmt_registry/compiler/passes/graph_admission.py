"""Validate private graph proposals without rewriting the committed corporate graph."""

import argparse
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from ..asts.graph_change import ACTIONS, DIRECTION, MERGER, QUESTIONS, SEPARATION

IDENTITY = re.compile(r"company:[A-Za-z0-9][A-Za-z0-9._:-]{0,149}\Z")


def valid_day(value):
    try:
        return date.fromisoformat(value).isoformat() == value
    except (TypeError, ValueError):
        return False


def valid_ref(item):
    try:
        loc = urlsplit(item["url"])
        return (
            loc.scheme == "https"
            and bool(loc.hostname)
            and not loc.username
            and not loc.password
            and valid_day(item["record_date"])
            and isinstance(item["record_locator"], str)
            and 0 < len(item["record_locator"].strip()) <= 400
            and item["class"] in {"official-filing", "public-judgment", "issuer-disclosure", "primary-archive"}
        )
    except (KeyError, TypeError, ValueError, AttributeError):
        return False


def party_ids(roles, names):
    result = []
    for role in names:
        row = roles.get(role)
        if not isinstance(row, list) or not row:
            return []
        for entity in row:
            if not isinstance(entity, str) or not IDENTITY.fullmatch(entity):
                return []
        result.append(tuple(sorted(row)))
    return result


def validate(proposals, known, existing=()):
    """Return separate assertions and research frontier, without mutating the graph."""
    blockers = Counter()
    results = []
    event_keys = set(existing)
    seen_nodes = set(known)
    candidates = set()
    deferred = set()
    for p in proposals:
        if not isinstance(p, dict):
            blockers["identity"] += 1
            results.append({"blocked": ["identity"]})
            continue
        problems = set()
        action, identity = p.get("action"), p.get("entity")
        kind, roles = p.get("kind"), p.get("roles")
        reviewed, refs = p.get("reviewed_parties", []), p.get("evidence")
        reviewer = p.get("reviewer")
        if not isinstance(reviewer, str) or not reviewer.strip() or not isinstance(refs, list) or not refs or not all(map(valid_ref, refs)):
            problems.add("evidence")
        ids = set()
        event = None
        if not isinstance(action, str) or action not in ACTIONS:
            problems.add("kind")
        elif action in {"add_node", "alias"}:
            if not isinstance(identity, str) or not IDENTITY.fullmatch(identity):
                problems.add("identity")
            else:
                ids.add(identity)
            if action == "add_node":
                if p.get("entity_type") != "legal_entity" or not p.get("jurisdiction"):
                    problems.add("identity")
                if isinstance(identity, str) and identity in seen_nodes:
                    problems.add("conflicts_and_frontier")
            elif not p.get("alias") or not isinstance(identity, str) or identity not in seen_nodes:
                problems.add("identity")
        else:
            required = (
                DIRECTION.get(kind)
                if isinstance(kind, str) and action == "edge"
                else (
                    MERGER
                    if kind == "statutory-merger" and action == "merge"
                    else SEPARATION
                    if kind in ("spin-off", "split-up", "trust-breakup") and action == "separation"
                    else None
                )
            )
            if not required:
                problems.add("kind")
            elif not isinstance(roles, dict) or set(roles) != set(required) or not (ids_by_role := party_ids(roles, required)):
                problems.add("direction")
            else:
                left, right = ids_by_role
                ids = set(left) | set(right)
                if len(ids) != len(left) + len(right) or (action == "edge" and (len(left) != 1 or len(right) != 1)):
                    problems.add("direction")
                if (action == "merge" and len(right) != 1) or (action == "separation" and len(left) != 1):
                    problems.add("direction")
                event = (action, kind, p.get("effective_on"), left, right) if valid_day(p.get("effective_on")) else None
                if event and event in event_keys:
                    problems.add("conflicts_and_frontier")
            if not valid_day(p.get("effective_on")) or p.get("date_basis") != "effective":
                problems.add("date")
            if action == "merge" and p.get("legal_effect") != "predecessors_absorbed":
                problems.add("continuity")
            if action == "separation" and p.get("legal_effect") not in ("parent_continues", "parent_ends"):
                problems.add("continuity")
        if ids and (not isinstance(reviewed, list) or not all(isinstance(x, str) for x in reviewed) or not ids <= set(reviewed)):
            problems.add("identity")
        unknown = ids - seen_nodes
        if action != "add_node" and unknown:
            candidates.update(unknown)
            problems.add("conflicts_and_frontier")
        if p.get("conflicting_evidence") is not False:
            problems.add("conflicts_and_frontier")
        if problems:
            blockers.update(problems)
            deferred.update(ids)
        elif action == "add_node":
            seen_nodes.add(identity)
            candidates.discard(identity)
        if not problems and event:
            event_keys.add(event)
        results.append({"proposal": len(results) + 1, "blocked": sorted(problems)})
    return {
        "graph_questions": QUESTIONS,
        "proposals": len(results),
        "blocked_proposals": sum(bool(r["blocked"]) for r in results),
        "blocking_questions": dict(sorted(blockers.items())),
        "private_frontier": sorted(candidates | deferred),
        "results": results,
        "applied_to_graph": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proposals", type=Path, help="Private proposal NDJSON")
    parser.add_argument("--known", type=Path, required=True, help="Private JSON list of reviewed canonical IDs")
    parser.add_argument("--existing", type=Path, help="Private JSON arrays of vetted event keys (action, kind, date, left, right)")
    args = parser.parse_args()
    known = json.loads(args.known.read_text())
    if not isinstance(known, list) or not all(isinstance(x, str) and IDENTITY.fullmatch(x) for x in known):
        parser.error("Known identities must be a private JSON list of valid company IDs.")
    if len(set(known)) != len(known):
        parser.error("Reviewed canonical IDs must be unique.")
    existing = []
    if args.existing:
        data = json.loads(args.existing.read_text())
        for action, kind, day, left, right in data:
            if not valid_day(day) or not isinstance(left, list) or not isinstance(right, list):
                parser.error("Invalid reviewed event key.")
            if not left or not right or not all(isinstance(x, str) and IDENTITY.fullmatch(x) for x in left + right):
                parser.error("Reviewed events must name valid canonical IDs on both sides.")
            existing.append((action, kind, day, tuple(sorted(left)), tuple(sorted(right))))
    with args.proposals.open(encoding="utf-8") as stream:
        result = validate((json.loads(line) for line in stream if line.strip()), known, existing)
    print(json.dumps(result, indent=2))
    return 1 if result["blocked_proposals"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
