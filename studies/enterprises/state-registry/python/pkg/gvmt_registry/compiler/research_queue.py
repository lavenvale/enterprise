"""Manually dispatch private, state-bounded corporate evidence research."""

import argparse
from contextlib import closing
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import sqlite3
from tempfile import NamedTemporaryFile
import time
from urllib.parse import urlsplit
from uuid import uuid4

from .asts.coverage import GATES
from .completeness import REVIEW, STATES, _readonly

QUESTIONS = dict(zip(GATES, (
    "What identifies this legal entity across records and distinguishes similarly named entities?",
    "When and where was it formed, and what contemporaneous record establishes this?",
    "What filings are available and what jurisdictions, dates and filing IDs do they cover?",
    "What names, status changes, dissolutions or restorations are documented, and when?",
    "What is the official or archived company website, and how do we match it to the entity?",
    "Where are the company's investor materials, reports, earnings releases and history?",
    "Which SEC identifiers and filings match this entity, across its active history?",
    "Which exchange listings, tickers, changes or delistings are documented and when?",
    "What dated price observations are supported, and what units and adjustments apply?",
    "What dated market capitalization observations or sourced calculation inputs are available?",
    "What dated P/E observations or price and trailing earnings inputs are available?",
    "What dated revenue values are reported, for which periods, currencies and reporting bases?",
    "What dated profit values are reported, for which periods, currencies and reporting bases?",
    "Which mergers, acquisitions, divestitures, spin-offs or separations are evidenced? Identify counterparties and effective dates.",
    "What parent, subsidiary, holding company, prior division or control links are documented and when?",
    "What antitrust cases, outcomes, decrees or breakups are documented, when and against whom?",
    "Which industries and sectors apply to the entity, and did classification change over time?",
    "What exact reference, page or record, date and scope support each proposed observation?",
), strict=True))
SCHEMA = """
CREATE TABLE settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE task(
    id TEXT PRIMARY KEY, subject TEXT NOT NULL UNIQUE, shard INTEGER NOT NULL,
    worker TEXT, lease TEXT, expires REAL NOT NULL DEFAULT 0, done INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX claimable ON task(shard, done, id, expires);
CREATE TABLE registry_ref(subject TEXT NOT NULL, source TEXT NOT NULL, record TEXT NOT NULL,
    PRIMARY KEY(subject,source,record)) WITHOUT ROWID;
CREATE TABLE evidence(task TEXT NOT NULL REFERENCES task(id), gate TEXT NOT NULL,
    reference TEXT NOT NULL, locator TEXT NOT NULL, sha256 TEXT NOT NULL, worker TEXT NOT NULL,
    PRIMARY KEY(task, gate, reference, locator, sha256));
"""
SHA256 = re.compile(r"[a-f0-9]{64}\Z")


def signature(work):
    """Bind operations to the audit inputs without hashing its large work database."""
    manifest = [list(work.execute("SELECT kind,sha256 FROM input ORDER BY id")),
                list(work.execute("SELECT name,value FROM setting ORDER BY name"))]
    return sha256(json.dumps(manifest, separators=(",", ":")).encode()).hexdigest()


def initialize(db, work, state, shards, limit):
    db.executescript(SCHEMA)
    with db:
        db.executemany("INSERT INTO settings VALUES (?,?)",
                       (("state", state), ("audit", signature(work)), ("shards", str(shards))))
        subjects = work.execute("""
            SELECT DISTINCT m.canonical FROM row_receipt r JOIN member m ON m.key=r.member
            WHERE r.state=? AND (SELECT COUNT(*) FROM satisfied s WHERE s.subject=m.canonical) < ?
            ORDER BY m.canonical LIMIT ?
        """, (state, len(GATES), limit))
        for (subject,) in subjects:
            task_id = sha256(f"enterprise-research-v1:{state}:{subject}".encode()).hexdigest()
            db.execute("INSERT INTO task(id,subject,shard) VALUES (?,?,?)",
                       (task_id, subject, int(task_id[:16], 16) % shards))
        for row in work.execute("""
            SELECT m.canonical, r.source, r.record FROM row_receipt r JOIN member m ON m.key=r.member WHERE r.state=?
        """, (state,)):
            db.execute("INSERT OR IGNORE INTO registry_ref SELECT ?,?,? WHERE EXISTS(SELECT 1 FROM task WHERE subject=?)",
                       (*row, row[0]))
        count = db.execute("SELECT COUNT(*) FROM task").fetchone()[0]
        if not count and not work.execute("SELECT 1 FROM row_receipt WHERE state=? LIMIT 1", (state,)).fetchone():
            raise ValueError("chosen state is absent from the audit ledger")
    return {"state": state, "shards": shards, "bundles": count, "questions_per_company": len(GATES)}


def unresolved(work, subject):
    satisfied = {g for (g,) in work.execute("SELECT gate FROM satisfied WHERE subject=?", (subject,))}
    return {g: prompt for g, prompt in QUESTIONS.items() if g not in satisfied}


def claim(db, work, state, shard, worker, ttl, subject=None):
    with db:
        db.execute("BEGIN IMMEDIATE")
        now = time.time()
        if subject is None:
            found = db.execute("""
                SELECT id,subject FROM task WHERE shard=? AND done=0 AND expires<=? ORDER BY id LIMIT 1
            """, (shard, now)).fetchone()
        else:
            assigned = db.execute("SELECT shard FROM task WHERE subject=?", (subject,)).fetchone()
            if not assigned or assigned[0] != shard:
                raise ValueError("subject has no task on this shard")
            found = db.execute("""
                SELECT id,subject FROM task WHERE subject=? AND done=0 AND expires<=?
            """, (subject, now)).fetchone()
        if not found:
            return None
        task_id, subject = found
        lease = uuid4().hex
        db.execute("UPDATE task SET worker=?,lease=?,expires=? WHERE id=?", (worker, lease, now + ttl, task_id))
        records = db.execute("""
            SELECT source,record FROM registry_ref WHERE subject=? ORDER BY source,record LIMIT 51
        """, (subject,)).fetchall()
        result = {"task_id": task_id, "lease": lease, "state": state, "subject": subject, "questions": unresolved(work, subject),
                  "registry_records": records[:50], "registry_records_truncated": len(records) > 50}
    return result


def submit(db, work, worker, path):
    if path.stat().st_size > 1_000_000:
        raise ValueError("result manifest too large")
    item = json.loads(path.read_text(encoding="utf-8"))
    task_id, lease, entries = (item[name] for name in ("task_id", "lease", "evidence"))
    if not isinstance(entries, list) or not 1 <= len(entries) <= 500:
        raise ValueError("a submission must contain source-backed evidence; use release to retry")
    with db:
        db.execute("BEGIN IMMEDIATE")
        found = db.execute("SELECT subject FROM task WHERE id=? AND lease=? AND worker=? AND expires>? AND done=0",
                           (task_id, lease, worker, time.time())).fetchone()
        if not found:
            raise ValueError("claim is no longer current")
        questions = unresolved(work, found[0])
        rows = []
        for entry in entries:
            gate, reference, locator, digest = (entry[key] for key in ("gate", "reference", "locator", "sha256"))
            url = urlsplit(reference)
            if gate not in questions or url.scheme != "https" or not url.hostname or url.username or url.password or url.query:
                raise ValueError("invalid gate or reference")
            if not isinstance(locator, str) or not locator.strip() or len(locator) > 512 or any(ord(c) < 32 for c in locator):
                raise ValueError("include a precise source locator")
            artifact = (path.parent / entry["artifact"]).resolve()
            if not artifact.is_relative_to(path.parent.resolve()) or not artifact.is_file() or not SHA256.fullmatch(digest):
                raise ValueError("source artifact must be a regular file next to the private result manifest")
            with artifact.open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError("source artifact digest does not match")
            rows.append((task_id, gate, reference, locator, digest, worker))
        db.executemany("INSERT INTO evidence VALUES (?,?,?,?,?,?)", rows)
        db.execute("UPDATE task SET done=1, lease=NULL WHERE id=?", (task_id,))
    return {"staged_receipts": len(rows), "unresolved_questions": len(questions), "status": "awaiting-review"}


def release(db, worker, task_id, lease):
    with db:
        changed = db.execute("""
            UPDATE task SET worker=NULL, lease=NULL, expires=0
            WHERE id=? AND worker=? AND lease=? AND done=0 AND expires>?
        """, (task_id, worker, lease, time.time())).rowcount
        if not changed:
            raise ValueError("claim is no longer current")
    return {"released": True}


def status(db, state):
    rows = db.execute("""
        SELECT shard, COUNT(*), SUM(done), SUM(CASE WHEN done=0 AND expires>? THEN 1 ELSE 0 END)
        FROM task GROUP BY shard ORDER BY shard
    """, (time.time(),))
    return {"state": state, "shards": [
        {"shard": shard, "bundles": total, "awaiting_review": done, "leased": leased, "ready": total - done - leased}
        for shard, total, done, leased in rows
    ], "staged_receipts": db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0]}


def export(db):
    """Write pending evidence, not approved reviews, as private NDJSON."""
    for row in db.execute("""
        SELECT t.subject, t.id, e.gate, e.reference, e.locator, e.sha256, e.worker
        FROM evidence e JOIN task t ON t.id=e.task ORDER BY t.subject,e.gate,e.reference,e.locator,e.sha256
    """):
        keys = ("subject", "task_id", "gate", "reference", "locator", "sha256", "worker")
        print(json.dumps(dict(zip(keys, row, strict=True))))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", required=True, type=Path, help="read-only completeness audit work DB")
    parser.add_argument("--queue", required=True, type=Path, help="private SQLite queue on a local disk")
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init")
    init.add_argument("--state", required=True, choices=sorted(STATES))
    init.add_argument("--shards", type=int, default=2)
    init.add_argument("--limit", type=int, help="optional explicit pilot cap; omitted visits the entire state")
    take = commands.add_parser("claim")
    take.add_argument("--shard", required=True, type=int)
    take.add_argument("--subject", help="optionally claim this exact audited subject on its assigned shard")
    take.add_argument("--lease-seconds", type=int, default=900)
    save = commands.add_parser("submit")
    save.add_argument("--result", required=True, type=Path)
    retry = commands.add_parser("release")
    retry.add_argument("--task-id", required=True)
    retry.add_argument("--lease", required=True)
    for command in (take, save, retry):
        command.add_argument("--worker", required=True)
    commands.add_parser("status")
    commands.add_parser("export", help="emit private proposals for independent review")
    args = parser.parse_args(argv)
    if args.command == "init" and (not 1 <= args.shards <= 256 or (args.limit is not None and args.limit <= 0)):
        parser.error("expect 1–256 shards and a positive pilot limit")
    if hasattr(args, "worker") and not REVIEW.fullmatch(args.worker):
        parser.error("invalid worker ID")
    try:
        with closing(_readonly(args.work)) as work:
            if args.command == "init":
                if not work.execute("SELECT 1 FROM row_receipt WHERE state=? LIMIT 1", (args.state,)).fetchone():
                    raise ValueError("state has no audit ledger rows")
                with NamedTemporaryFile(dir=args.queue.parent, prefix=".research-", delete=False) as stream:
                    scratch = Path(stream.name)
                try:
                    with closing(sqlite3.connect(scratch)) as db:
                        answer = initialize(db, work, args.state, args.shards, args.limit if args.limit is not None else -1)
                    args.queue.hardlink_to(scratch)
                finally:
                    scratch.unlink(missing_ok=True)
            else:
                uri = args.queue.resolve().as_uri() + "?mode=rw"
                with closing(sqlite3.connect(uri, uri=True, timeout=30)) as db:
                    settings = dict(db.execute("SELECT key,value FROM settings"))
                    if settings["audit"] != signature(work):
                        raise ValueError("queue belongs to a different audit snapshot")
                    state = settings["state"]
                    if args.command == "claim":
                        if not 0 <= args.shard < int(settings["shards"]) or not 1 <= args.lease_seconds <= 86400:
                            parser.error("invalid shard or lease duration")
                        answer = claim(db, work, state, args.shard, args.worker, args.lease_seconds, args.subject)
                    elif args.command == "submit":
                        answer = submit(db, work, args.worker, args.result)
                    elif args.command == "release":
                        answer = release(db, args.worker, args.task_id, args.lease)
                    elif args.command == "export":
                        export(db)
                        return 0
                    else:
                        answer = status(db, state)
        print(json.dumps(answer))
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error):
        parser.exit(2, "research queue rejected its inputs, claim or result\n")


if __name__ == "__main__":
    raise SystemExit(main())
