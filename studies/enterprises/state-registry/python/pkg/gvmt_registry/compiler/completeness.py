"""Offline, fail-closed audit of corporate research completeness.

Sources are read only. The work database holds IDs and evidence receipts, not
corporate payloads; only the aggregate JSON should be distributed publicly.
"""

import argparse
from collections import Counter
from contextlib import closing
from datetime import date
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import sqlite3
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from xml.etree.ElementTree import ParseError, iterparse

from .asts.coverage import DATASET_GATES, GATES
from .passes.observations import history_leads, transaction_lead

NA_REASONS = frozenset({"private-unlisted", "no-obligation", "no-verified-activity", "pre-web", "pre-market"})
NA_ALLOWED = frozenset(
    {
        "website",
        "issuer-material",
        "sec",
        "listing",
        "prices",
        "market-cap",
        "pe",
        "revenue",
        "profit",
        "transactions",
        "ownership",
        "antitrust",
    }
)
STATES = frozenset(
    (
        "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI "
        "MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX "
        "UT VT VA WA WV WI WY"
    ).split()
)
KEY = re.compile(r"[A-Za-z0-9._:/-]{1,512}\Z")
REVIEW = re.compile(r"[A-Za-z0-9._-]{1,120}\Z")
DATASET = "@dataset"
SCHEMA = """
CREATE TABLE input(id INTEGER PRIMARY KEY, kind TEXT NOT NULL, sha256 TEXT NOT NULL);
CREATE TABLE member(key TEXT PRIMARY KEY, canonical TEXT NOT NULL);
CREATE TABLE row_receipt(
    input INTEGER NOT NULL, state TEXT NOT NULL, source TEXT NOT NULL, record TEXT NOT NULL,
    member TEXT NOT NULL, PRIMARY KEY(input,state,source,record)
) WITHOUT ROWID;
CREATE TABLE graph_receipt(node TEXT PRIMARY KEY, input INTEGER NOT NULL, member TEXT NOT NULL);
CREATE TABLE graph_lead(input INTEGER NOT NULL, member TEXT NOT NULL, kind TEXT NOT NULL,
                        event_on TEXT NOT NULL, reference TEXT NOT NULL,
                        PRIMARY KEY(input,member,kind,event_on,reference)) WITHOUT ROWID;
CREATE TABLE review(
    subject TEXT NOT NULL, gate TEXT NOT NULL, rating TEXT NOT NULL, reference TEXT NOT NULL,
    as_of TEXT NOT NULL, reviewer TEXT NOT NULL, rationale TEXT NOT NULL, receipt INTEGER NOT NULL,
    line INTEGER NOT NULL, PRIMARY KEY(subject,gate,receipt,line)
) WITHOUT ROWID;
CREATE TABLE join_receipt(
    member TEXT NOT NULL, canonical TEXT NOT NULL, reference TEXT NOT NULL,
    as_of TEXT NOT NULL, reviewer TEXT NOT NULL, receipt INTEGER NOT NULL,
    line INTEGER NOT NULL, PRIMARY KEY(member,receipt,line)
) WITHOUT ROWID;
CREATE TABLE company(subject TEXT PRIMARY KEY) WITHOUT ROWID;
CREATE TABLE satisfied(subject TEXT, gate TEXT, PRIMARY KEY(subject,gate)) WITHOUT ROWID;
CREATE TABLE audit_issue(reason TEXT PRIMARY KEY, count INTEGER NOT NULL);
CREATE TABLE setting(name TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def _key(value):
    return isinstance(value, str) and KEY.fullmatch(value) is not None


def _day(value):
    try:
        return date.fromisoformat(value).isoformat() == value
    except (TypeError, ValueError):
        return False


def _source(path, kind, db):
    with path.open("rb") as stream:
        sha = file_digest(stream, "sha256").hexdigest()
    return db.execute("INSERT INTO input(kind,sha256) VALUES (?,?)", (kind, sha)).lastrowid


def _readonly(path):
    path = path.resolve(strict=True)
    journal = path.with_name(path.name + "-wal")
    if journal.exists() and journal.stat().st_size:
        raise ValueError("use a stable SQLite snapshot without uncheckpointed WAL data")
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)


def _graph(path, db, issues):
    receipt = _source(path, "graphml", db)
    # Keep only IDs; discard complete subtrees from the parser's retained tree.
    stack = []
    keys = {}
    for event, elem in iterparse(path, events=("start", "end")):
        if event == "start":
            stack.append(elem)
            continue
        tag = elem.tag.rsplit("}", 1)[-1]
        if tag == "key":
            keys[elem.get("id")] = elem.get("attr.name")
        if tag in {"node", "edge"}:
            data = {keys.get(child.get("key")): child.text for child in elem}
        if tag == "node":
            key = elem.get("id")
            if not _key(key):
                issues["invalid_graph_node"] += 1
            else:
                member = "graph:" + key
                db.execute("INSERT OR IGNORE INTO member VALUES (?,?)", (member, member))
                try:
                    db.execute("INSERT INTO graph_receipt VALUES (?,?,?)", (key, receipt, member))
                except sqlite3.IntegrityError:
                    issues["duplicate_graph_node"] += 1
                for kind, day, ref in history_leads(data.get("dated_history")):
                    db.execute("INSERT OR IGNORE INTO graph_lead VALUES (?,?,?,?,?)", (receipt, member, kind, day, ref))
        if tag == "edge" and (lead := transaction_lead(data)):
            for endpoint in (elem.get("source"), elem.get("target")):
                if _key(endpoint):
                    db.execute("INSERT OR IGNORE INTO graph_lead VALUES (?,?,?,?,?)", (receipt, "graph:" + endpoint, *lead))
        stack.pop()
        if stack and tag != "data":
            stack[-1].remove(elem)


def _registry_key(value):
    # Publisher IDs may contain legitimate spaces and punctuation. Preserve
    # equality without making those strings work-queue syntax or public data.
    if not isinstance(value, str) or not value.strip() or "\x00" in value or len(value) > 4096:
        return None
    if _key(value) and not value.startswith("encoded:"):
        return value
    return "encoded:" + sha256(value.encode("utf-8")).hexdigest()


def _registry(path, db, issues):
    receipt = _source(path, "registry-sqlite", db)
    with closing(_readonly(path)) as source:
        source.execute("PRAGMA query_only=ON")
        for state, key, record, identity in source.execute("SELECT state, source_key, record_key, entity_key FROM registry_record"):
            key, record, identity = map(_registry_key, (key, record, identity))
            if not (state in STATES or state == "DC") or not all((key, record, identity)):
                issues["invalid_registry_record"] += 1
                continue
            # Source rows are not companies. State-local registry entity keys
            # are provisional until reviewed and explicitly linked.
            member = "registry:" + state + ":" + identity
            db.execute("INSERT OR IGNORE INTO member VALUES (?,?)", (member, member))
            try:
                db.execute("INSERT INTO row_receipt VALUES (?,?,?,?,?)", (receipt, state, key, record, member))
            except sqlite3.IntegrityError:
                issues["duplicate_registry_row"] += 1


def _review_fields(item, as_of):
    value, day, reviewer = (item[k] for k in ("reference", "as_of", "reviewer"))
    url = urlsplit(value)
    if (
        url.scheme != "https"
        or not url.hostname
        or url.username
        or url.password
        or url.query
        or not _day(day)
        or day > as_of
        or not REVIEW.fullmatch(reviewer)
    ):
        raise ValueError("invalid review provenance")
    return value, day, reviewer


def _entries(path, kind, db, issues):
    if path is None:
        return
    receipt = _source(path, kind, db)
    with path.open(encoding="utf-8") as stream:
        for line, raw in enumerate(stream, 1):
            try:
                item = json.loads(raw)
                yield receipt, line, item
            except (ValueError, TypeError):
                issues["invalid_" + kind] += 1


def _joins(path, db, issues, as_of):
    for receipt, line, item in _entries(path, "join", db, issues):
        try:
            member, canonical = item["member"], item["canonical"]
            if not _key(member) or not _key(canonical) or not canonical.startswith("company:"):
                raise ValueError("invalid reviewed member assignment")
            exists = db.execute("SELECT 1 FROM member WHERE key=?", (member,)).fetchone()
            if not exists:
                issues["orphan_join"] += 1
                continue
            db.execute("INSERT INTO join_receipt VALUES (?,?,?,?,?,?,?)", (member, canonical, *_review_fields(item, as_of), receipt, line))
        except (KeyError, ValueError, TypeError, AttributeError):
            issues["invalid_join"] += 1
    # Conflicting or duplicate assignments block rather than claiming a match.
    db.execute("""
        UPDATE member SET canonical=(SELECT MIN(j.canonical) FROM join_receipt j WHERE j.member=member.key)
        WHERE key IN (SELECT member FROM join_receipt GROUP BY member HAVING COUNT(*)=1)
    """)
    issues["duplicate_or_conflicting_join"] += db.execute("""
        SELECT COUNT(*) FROM (SELECT member FROM join_receipt GROUP BY member HAVING COUNT(*)>1)
    """).fetchone()[0]
    db.execute("INSERT INTO company SELECT DISTINCT canonical FROM member")


def _reviews(path, db, issues, as_of, states):
    for receipt, line, item in _entries(path, "review", db, issues):
        try:
            subject, gate, rating = item["subject"], item["gate"], item["status"]
            if subject == DATASET:
                if gate not in DATASET_GATES or rating == "not_applicable":
                    raise ValueError("invalid dataset gate")
                if rating == "verified" and gate == "all-states" and states != STATES:
                    issues["state_review_disagrees_with_ledger"] += 1
                    continue
                if (
                    rating == "verified"
                    and gate == "dated-history"
                    and (item.get("coverage_start") != "1776-01-01" or item.get("coverage_through") != as_of)
                ):
                    raise ValueError("dated review must account for the full requested period")
            else:
                if not _key(subject) or gate not in GATES:
                    raise ValueError("invalid company gate")
                if not db.execute("SELECT 1 FROM company WHERE subject=?", (subject,)).fetchone():
                    issues["orphan_review"] += 1
                    continue
            if rating not in {"verified", "not_applicable", "source_reported", "no_record", "conflicting", "lead"}:
                raise ValueError("invalid rating")
            rationale = item.get("rationale", "")
            if rating == "not_applicable" and (gate not in NA_ALLOWED or rationale not in NA_REASONS):
                raise ValueError("waivers require an explicit applicability finding")
            if rating != "not_applicable" and rationale:
                raise ValueError("applicability findings may only accompany an explicit waiver")
            if gate == "identity" and rating == "verified" and not subject.startswith("company:"):
                issues["identity_review_without_join"] += 1
                continue
            db.execute(
                "INSERT INTO review VALUES (?,?,?,?,?,?,?,?,?)",
                (subject, gate, rating, *_review_fields(item, as_of), rationale, receipt, line),
            )
        except (KeyError, ValueError, TypeError, AttributeError):
            issues["invalid_review"] += 1
    issues["duplicate_or_conflicting_review"] += db.execute("""
        SELECT COUNT(*) FROM (SELECT subject,gate FROM review GROUP BY subject,gate HAVING COUNT(*)>1)
    """).fetchone()[0]
    db.execute("""
        INSERT INTO satisfied SELECT subject,gate FROM review
        GROUP BY subject,gate HAVING COUNT(*)=1 AND MIN(rating) IN ('verified','not_applicable')
    """)


def _count(db, table):
    # Only called with static schema names from this module.
    return db.execute("SELECT COUNT(*) FROM " + table).fetchone()[0]


def audit(args):
    """Return the public aggregate and keep the compact private research queue."""
    out = args.work.resolve()
    if out.exists():
        raise ValueError("work database already exists; use a new path")
    issues = Counter()
    with NamedTemporaryFile(dir=out.parent, prefix=".completeness-", delete=False) as temporary:
        scratch = Path(temporary.name)
    try:
        with closing(sqlite3.connect(scratch)) as db, db:
            db.executescript(SCHEMA)
            _graph(args.graph, db, issues)
            for path in args.ledger:
                _registry(path, db, issues)
            db.execute("CREATE INDEX row_source ON row_receipt(state,source,record)")
            issues["duplicate_source_identity"] += db.execute("""
                SELECT COUNT(*) FROM (SELECT state,source,record FROM row_receipt
                    GROUP BY state,source,record HAVING COUNT(*)>1)
            """).fetchone()[0]
            states = STATES.intersection(row[0] for row in db.execute("SELECT DISTINCT state FROM row_receipt"))
            _joins(args.joins, db, issues, args.as_of)
            _reviews(args.reviews, db, issues, args.as_of, states)
            distinct = _count(db, "company")
            if not distinct:
                issues["empty_company_universe"] += 1
            reviewed = dict(db.execute("SELECT gate,COUNT(*) FROM satisfied GROUP BY gate"))
            gates = {g: {"resolved": reviewed.get(g, 0), "unresolved": distinct - reviewed.get(g, 0)} for g in GATES}
            dataset = {g: bool(reviewed.get(g)) for g in DATASET_GATES}
            db.executemany("INSERT INTO audit_issue VALUES (?,?)", sorted((k, v) for k, v in issues.items() if v))
            db.executemany("INSERT INTO setting VALUES (?,?)", (("as_of", args.as_of), ("policy_version", "1")))
            db.execute("CREATE INDEX member_subject ON member(canonical)")
            aggregate = {
                "policy_version": 1,
                "as_of": args.as_of,
                "graph_nodes": _count(db, "graph_receipt"),
                "registry_rows": _count(db, "row_receipt"),
                "source_registry_rows_read": _count(db, "row_receipt")
                + issues["invalid_registry_record"]
                + issues["duplicate_registry_row"],
                "structured_native_leads": {
                    "graph_formation_nodes": db.execute("SELECT COUNT(DISTINCT member) FROM graph_lead WHERE kind='formation'").fetchone()[
                        0
                    ],
                    "graph_transaction_nodes": db.execute(
                        "SELECT COUNT(DISTINCT l.member) FROM graph_lead l JOIN member m ON l.member=m.key WHERE l.kind='transactions'"
                    ).fetchone()[0],
                    "registry_entity_candidates": db.execute("SELECT COUNT(DISTINCT member) FROM row_receipt").fetchone()[0],
                },
                "registry_record_identities": db.execute("""
                    SELECT COUNT(*) FROM (SELECT state,source,record FROM row_receipt GROUP BY state,source,record)
                """).fetchone()[0],
                "registry_candidate_keys": db.execute("SELECT COUNT(*) FROM member WHERE key LIKE 'registry:%'").fetchone()[0],
                "states_with_registry_rows": len(states),
                "states_without_registry_rows": sorted(STATES - states),
                "provisional_candidates": db.execute("SELECT COUNT(*) FROM company WHERE subject NOT LIKE 'company:%'").fetchone()[0],
                "canonical_companies": db.execute("SELECT COUNT(*) FROM company WHERE subject LIKE 'company:%'").fetchone()[0],
                "candidate_count": distinct,
                "company_gates": gates,
                "dataset_gates": dataset,
                "issues": {k: v for k, v in sorted(issues.items()) if v},
            }
            aggregate["complete"] = not any(issues.values()) and all(dataset.values()) and not any(g["unresolved"] for g in gates.values())
        # A hard link publishes only a complete run and will not overwrite an
        # existing path, even if it was created while this audit was running.
        out.hardlink_to(scratch)
    finally:
        scratch.unlink(missing_ok=True)
    return aggregate


def queue(args):
    """Read unresolved candidate bundles using a stable lexicographic cursor."""
    remaining = args.limit
    with closing(_readonly(args.work)) as db:
        if args.dataset:
            resolved = {g for (g,) in db.execute("SELECT gate FROM satisfied WHERE subject=?", (DATASET,))}
            print(json.dumps({"remaining": [g for g in DATASET_GATES if g not in resolved]}))
            return 0
        query = """
            SELECT subject FROM company WHERE subject>? AND
            (SELECT COUNT(*) FROM satisfied WHERE satisfied.subject=company.subject) < ?
            ORDER BY subject LIMIT ?
        """
        for (subject,) in db.execute(query, (args.after, len(GATES), remaining)):
            resolved = {g for (g,) in db.execute("SELECT gate FROM satisfied WHERE subject=?", (subject,))}
            print(json.dumps({"cursor": subject, "remaining": [g for g in GATES if g not in resolved]}))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("audit", help="write aggregate JSON; exit 1 for any unresolved gate")
    run.add_argument("--graph", type=Path, required=True)
    run.add_argument("--ledger", type=Path, action="append", required=True)
    run.add_argument("--joins", type=Path, help="reviewed member-to-company NDJSON")
    run.add_argument("--reviews", type=Path, help="reviewed gate decisions NDJSON")
    run.add_argument("--as-of", required=True)
    run.add_argument("--work", type=Path, required=True, help="new private SQLite work database")
    work = sub.add_parser("queue", help="page unresolved private research work")
    work.add_argument("--work", type=Path, required=True)
    work.add_argument("--after", default="")
    work.add_argument("--dataset", action="store_true", help="show the unresolved dataset gates")
    work.add_argument("--limit", type=int, default=100)
    args = parser.parse_args(argv)
    try:
        if args.command == "queue":
            if not (1 <= args.limit <= 10_000):
                parser.error("--limit must be between 1 and 10000")
            return queue(args)
        if not _day(args.as_of) or args.as_of < "1776-01-01" or args.as_of > date.today().isoformat():
            parser.error("--as-of must be a date from 1776-01-01 through today")
        aggregate = audit(args)
        print(json.dumps(aggregate, indent=2))
        return 0 if aggregate["complete"] else 1
    except (OSError, ValueError, ParseError, sqlite3.Error):
        # Do not echo paths or input values into CI logs.
        parser.exit(2, "completeness audit could not read or write its configured inputs\n")


if __name__ == "__main__":
    raise SystemExit(main())
