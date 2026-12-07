"""Run one resumable collection pass over explicitly selected public API feeds."""

import argparse
import fcntl
import json
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from threading import Lock
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

from .api import get_adapter
from .ingest import ingest_api, signature
from .models import Access
from .store import Store


def retry_at(error, now, attempts):
    delay = timedelta(minutes=min(360, 15 * 2 ** min(5, attempts - 1)))
    header = (getattr(error, "headers", None) or {}).get("Retry-After")
    if header:
        try:
            provider_time = now + timedelta(seconds=int(header)) if header.isdigit() else parsedate_to_datetime(header)
            if provider_time.tzinfo is None:
                provider_time = provider_time.replace(tzinfo=UTC)
            return max(now + delay, provider_time)
        except (ValueError, OverflowError, TypeError):
            pass
    return now + delay


def write_json(path, value):
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    pending.replace(path)


def collect(root, adapter, source, pages, page_size, recheck):
    code = adapter.profile.code
    # State and source key come from the verified, version-controlled API catalog, never from a URL.
    work = root / code / source.key
    work.mkdir(parents=True, exist_ok=True)
    status_path = work / "status.json"
    previous = json.loads(status_path.read_text()) if status_path.exists() else {}
    now = datetime.now(UTC)
    mapping = signature(source)
    if previous.get("retry_after") and datetime.fromisoformat(previous["retry_after"]) > now:
        return previous | {"deferred": True}
    if previous.get("status") == "blocked" and previous.get("mapping") == mapping and not recheck:
        return previous | {"deferred": True}

    if previous.get("status") == "exhausted" and previous.get("integrity_ok") and previous.get("mapping") == mapping:
        return previous | {"already_complete": True}

    ledger_path = work / f"{mapping[:16]}.sqlite"
    result = {"state": code, "source": source.key, "citation": source.citation, "coverage": source.coverage, "mapping": mapping}
    attempts = (previous.get("attempts", 0) if previous.get("mapping") == mapping else 0) + 1
    store = Store.sqlite(ledger_path)
    with closing(store.connection):
        checkpoint = store.get_checkpoint(code, source.key)
        if checkpoint and checkpoint["done"]:
            result.update(status="exhausted", checkpoint=checkpoint, already_complete=True, attempts=0)
        else:
            try:
                checkpoint = ingest_api(store, adapter, source, page_size=page_size, max_pages=pages, require_revision=True)
                result.update(status="exhausted" if checkpoint["done"] else "progress", checkpoint=checkpoint, attempts=0)
            except (HTTPError, URLError, TimeoutError, ValueError, KeyError) as error:
                temporary = (
                    error.code in {429, 500, 502, 503, 504}
                    if isinstance(error, HTTPError)
                    else isinstance(error, (URLError, TimeoutError))
                )
                result.update(
                    status="retry" if temporary else "blocked",
                    attempts=attempts,
                    error=f"HTTP {error.code}" if isinstance(error, HTTPError) else f"{type(error).__name__}: {error}",
                    checkpoint=store.get_checkpoint(code, source.key),
                )
                if temporary:
                    result["retry_after"] = retry_at(error, datetime.now(UTC), attempts).isoformat()
        if result["status"] == "exhausted":
            result["normalized_rows"] = store.counts()["registry_record"]
            result["integrity_ok"] = store.execute("PRAGMA quick_check").fetchone()[0] == "ok"
            if not result["integrity_ok"]:
                result.update(status="blocked", error="SQLite integrity check failed.")
            elif "source_record_identifier" in (source.fields or {}) and (
                result["normalized_rows"] != checkpoint["source_rows"] or checkpoint["rejected"]
            ):
                result.update(status="blocked", error="Publisher system rows did not reconcile with the local ledger.")
    result["checked_at"] = datetime.now(UTC).isoformat()
    write_json(status_path, result)
    return result


def run(root, jobs, workers=4, pages=10, page_size=10000, recheck=False):
    root.mkdir(parents=True, exist_ok=True)
    hosts = {urlsplit(s.url).hostname: Lock() for _, s in jobs}

    def work(job):
        a, s = job
        with hosts[urlsplit(s.url).hostname]:
            return collect(root, a, s, pages, page_size, recheck)

    with (root / "collector.lock").open("a") as lease:
        try:
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("A collection pass is already using this workspace.") from error
        with ThreadPoolExecutor(max_workers=workers) as executor:
            futures = [(job, executor.submit(work, job)) for job in jobs]
            results = []
            for (adapter, source), future in futures:
                try:
                    results.append(future.result())
                except Exception as error:
                    # Surprise failures need operator review, but must not cancel independent sources.
                    results.append(
                        {"state": adapter.profile.code, "source": source.key, "status": "error", "error": str(error)}
                    )
        write_json(root / "latest-pass.json", results)
        return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("workspace", type=Path)
    p.add_argument("sources", metavar="STATE:SOURCE", nargs="+")
    p.add_argument("--workers", type=int, default=4, choices=range(1, 5))
    p.add_argument("--pages", type=int, default=10)
    p.add_argument("--page-size", type=int, default=10000)
    p.add_argument("--recheck-blocked", action="store_true", help="After a reviewed access or adapter correction")
    args = p.parse_args()
    if args.pages < 1 or not 1 <= args.page_size <= 50_000:
        p.error("Pass a positive page budget and a page size from 1 to 50,000.")
    jobs = []
    for item in sorted(set(args.sources)):
        try:
            code, key = item.split(":", 1)
            adapter = get_adapter(code.upper())
            source = adapter.source(key)
        except (KeyError, ValueError):
            p.error(f"Unknown registry source: {item}")
        if source.access is not Access.API or urlsplit(source.url or "").scheme != "https":
            p.error(f"{item} is not a verified public HTTPS API source.")
        jobs.append((adapter, source))
    print(json.dumps(run(args.workspace, jobs, args.workers, args.pages, args.page_size, args.recheck_blocked), indent=2))


if __name__ == "__main__":
    main()
