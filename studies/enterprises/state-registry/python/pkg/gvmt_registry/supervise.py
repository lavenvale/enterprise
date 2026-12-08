"""Run one resumable collection pass over explicitly selected public API feeds."""

import argparse
import fcntl
import json
import os
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, ThreadPoolExecutor, wait
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from hashlib import sha256
from multiprocessing import get_context
from pathlib import Path
from time import monotonic
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit

from .api import get_adapter
from .collection.concurrency import ThroughputController
from .ingest import ingest_api, signature
from .models import Access
from .retry import retry_at as retry_at
from .store import Store


def write_json(path, value):
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    pending.replace(path)


def collect(root, adapter, source, pages, page_size, recheck):
    host = urlsplit(source.url).hostname
    try:
        with publisher_lease(root, host):
            until = read_host_hold(root, host)
            if until and datetime.fromisoformat(until) > datetime.now(UTC):
                return {"state": adapter.profile.code, "source": source.key, "status": "retry",
                        "deferred": True, "retry_after": until, "reason": "publisher cooldown"}
            return _collect(root, adapter, source, pages, page_size, recheck)
    except PublisherBusy:
        return {"state": adapter.profile.code, "source": source.key, "status": "retry",
                "deferred": True, "reason": "publisher already in use"}


def _collect(root, adapter, source, pages, page_size, recheck):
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
        starting_rows = (checkpoint or {}).get("accepted", 0)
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
                    save_host_hold(root, urlsplit(source.url).hostname, result["retry_after"])
        if result["status"] == "exhausted":
            result["normalized_rows"] = store.counts()["registry_record"]
            result["integrity_ok"] = store.execute("PRAGMA quick_check").fetchone()[0] == "ok"
            if not result["integrity_ok"]:
                result.update(status="blocked", error="SQLite integrity check failed.")
            elif "source_record_identifier" in (source.fields or {}) and (
                result["normalized_rows"] != checkpoint["source_rows"] or checkpoint["rejected"]
            ):
                result.update(status="blocked", error="Publisher system rows did not reconcile with the local ledger.")
    result["new_rows"] = max(0, (result.get("checkpoint") or {}).get("accepted", 0) - starting_rows)
    result["checked_at"] = datetime.now(UTC).isoformat()
    write_json(status_path, result)
    return result


DEFAULT_WORKERS = 10
DEFAULT_THREADS_PER_WORKER = 8
MAX_WORKERS = 64


class PublisherBusy(RuntimeError):
    """Another command is using this publisher in the workspace."""


def publisher_receipt(root, host):
    return root / "publisher-cooldowns" / (sha256(host.encode()).hexdigest() + ".json")


def read_host_hold(root, host):
    legacy = root / "publisher-cooldowns.json"
    old = json.loads(legacy.read_text()).get(host) if legacy.exists() else None
    receipt = publisher_receipt(root, host)
    new = json.loads(receipt.read_text())["retry_after"] if receipt.exists() else None
    return max((value for value in (old, new) if value), key=datetime.fromisoformat, default=None)


def save_host_hold(root, host, until):
    existing = read_host_hold(root, host)
    if not existing or datetime.fromisoformat(until) > datetime.fromisoformat(existing):
        write_json(publisher_receipt(root, host), {"retry_after": until})


@contextmanager
def publisher_lease(root, host):
    pending = publisher_receipt(root, host).with_suffix(".lock")
    pending.parent.mkdir(exist_ok=True, parents=True)
    with pending.open("a") as lease:
        try:
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise PublisherBusy("Publisher already in use") from exc
        yield


@contextmanager
def workspace_lease(root):
    root.mkdir(parents=True, exist_ok=True)
    with (root / "collector.lock").open("a") as lease:
        try:
            fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("A collection pass is already using this workspace.") from error
        (root / "publisher-cooldowns").mkdir(exist_ok=True)
        yield


def dispatch(root, jobs, workers, pages, page_size, recheck, adaptive):
    jobs = tuple(jobs)
    pending = dict(enumerate(jobs))
    hosts = {i: urlsplit(source.url).hostname for i, (_, source) in pending.items()}
    cap = min(workers, max(1, len(set(hosts.values()))))
    controller = ThroughputController(cap) if adaptive else None
    results = {}
    samples = []
    cooldowns = {}
    for host in set(hosts.values()):
        if (until := read_host_hold(root, host)):
            cooldowns[host] = until
    with ThreadPoolExecutor(max_workers=cap) as pool:
        running = {}
        sample_start = monotonic()
        observed_rows = 0
        while pending or running:
            busy = {hosts[i] for i in running.values()}
            limit = controller.limit if controller else cap
            for i, (adapter, source) in list(pending.items()):
                host = hosts[i]
                until = cooldowns.get(host)
                if until and datetime.fromisoformat(until) > datetime.now(UTC):
                    results[i] = {"state": adapter.profile.code, "source": source.key, "status": "retry",
                                  "deferred": True, "retry_after": until, "reason": "publisher cooldown"}
                    del pending[i]
                elif len(running) < limit and host not in busy:
                    running[pool.submit(collect, root, adapter, source, pages, page_size, recheck)] = i
                    busy.add(host)
                    del pending[i]
            if not running:
                continue
            done, _ = wait(running, return_when=FIRST_COMPLETED)
            congested = False
            for future in sorted(done, key=running.__getitem__):
                i = running.pop(future)
                adapter, source = jobs[i]
                try:
                    result = future.result()
                except Exception as error:
                    # Preserve independent source progress when an adapter raises unexpectedly.
                    result = {"state": adapter.profile.code, "source": source.key, "status": "error",
                              "error": str(error)}
                results[i] = result
                if not result.get("deferred") and not result.get("already_complete"):
                    observed_rows += result.get("new_rows", 0)
                if result.get("retry_after"):
                    host = hosts[i]
                    until = result["retry_after"]
                    if host not in cooldowns or datetime.fromisoformat(until) > datetime.fromisoformat(cooldowns[host]):
                        cooldowns[host] = until
                    congested |= not result.get("deferred")
            if controller and (congested or observed_rows > 0):
                elapsed = max(monotonic() - sample_start, 0.001)
                rate = observed_rows / elapsed
                next_limit = controller.observe(rate, congested=congested)
                samples.append({"rows_per_second": round(rate, 2), "congested": congested,
                                "previous_limit": limit, "next_limit": next_limit})
                observed_rows = 0
                sample_start = monotonic()
    summary = {"pid": os.getpid(), "adaptive": adaptive, "configured_ceiling": workers,
               "eligible_hosts": len(set(hosts.values())), "effective_ceiling": cap, "samples": samples}
    return [results[i] for i in sorted(results)], summary


def run(root, jobs, workers=DEFAULT_WORKERS, pages=10, page_size=10000, recheck=False, *, adaptive=False):
    """Single-process reference runner; the CLI uses the multicore scheduler."""
    if not 1 <= workers <= MAX_WORKERS:
        raise ValueError(f"Threads must be between 1 and {MAX_WORKERS}.")
    with workspace_lease(root):
        ordered, summary = dispatch(root, jobs, workers, pages, page_size, recheck, adaptive)
        write_json(root / "latest-pass.json", ordered)
        write_json(root / "latest-workers.json", summary)
    return ordered


def publisher_shards(jobs, cores):
    hosts = {}
    for i, (_, source) in enumerate(jobs):
        host = urlsplit(source.url).hostname
        if host is None:
            raise ValueError("Publisher source URL must have a hostname.")
        hosts.setdefault(host, []).append(i)
    if not hosts:
        return []
    shards = [[] for _ in range(min(cores, len(hosts)))]
    # Largest publisher groups first; distinct hosts maximize the useful
    # process count, then additional hosts balance per-process queue depth.
    for indices in sorted(hosts.values(), key=len, reverse=True):
        min(shards, key=len).extend(indices)
    return shards


def run_processes(root, jobs, workers=None, threads=DEFAULT_THREADS_PER_WORKER, pages=10, page_size=10000, recheck=False):
    """Run core-sized processes, each with controller-governed request threads."""
    cores = cpu_workers()
    workers = cores if workers is None else min(workers, cores)
    if workers < 1 or not 1 <= threads <= MAX_WORKERS:
        raise ValueError("At least one process and a thread ceiling between 1 and 64 are required.")
    jobs = tuple(jobs)
    shards = publisher_shards(jobs, workers)
    indexed = {}
    telemetry = []
    with workspace_lease(root):
        if shards:
            # Spawn does not inherit the coordinator's workspace lock, or live SQLite handles.
            with ProcessPoolExecutor(max_workers=len(shards), mp_context=get_context("spawn"), max_tasks_per_child=1) as pool:
                futures = [(shard, pool.submit(dispatch, root, [jobs[i] for i in shard], threads,
                                               pages, page_size, recheck, True)) for shard in shards]
                for shard, future in futures:
                    try:
                        outputs, sample = future.result()
                    except Exception as error:
                        outputs = [{"state": jobs[i][0].profile.code, "source": jobs[i][1].key,
                                    "status": "error", "error": str(error)} for i in shard]
                    else:
                        telemetry.append(sample)
                    indexed.update(zip(shard, outputs, strict=True))
        ordered = [indexed[i] for i in range(len(jobs))]
        write_json(root / "latest-pass.json", ordered)
        write_json(root / "latest-workers.json", {"available_cores": cores, "process_ceiling": workers,
                                                  "assigned_shards": len(shards), "thread_ceiling": threads,
                                                  "worker_processes": telemetry})
    return ordered


def cpu_workers():
    count = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else (os.cpu_count() or 1)
    try:
        quota, period = Path("/sys/fs/cgroup/cpu.max").read_text().split()
        if quota != "max":
            count = min(count, max(1, int(quota) // int(period)))
    except (OSError, ValueError, ZeroDivisionError):
        pass
    return max(1, count)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("workspace", type=Path)
    p.add_argument("sources", metavar="STATE:SOURCE", nargs="+")
    p.add_argument("--workers", type=int, default=0, metavar="N",
                   help="Process ceiling. Default 0 uses available CPU cores; lower values can cap it.")
    p.add_argument("--threads-per-worker", type=int, default=DEFAULT_THREADS_PER_WORKER, metavar="N",
                   help="PID request-thread ceiling per process, not a fixed active count.")
    p.add_argument("--adaptive", action="store_true", help=argparse.SUPPRESS)  # retained for earlier commands
    p.add_argument("--pages", type=int, default=10)
    p.add_argument("--page-size", type=int, default=10000)
    p.add_argument("--recheck-blocked", action="store_true", help="After a reviewed access or adapter correction")
    args = p.parse_args()
    if args.pages < 1 or not 1 <= args.page_size <= 50_000:
        p.error("Pass a positive page budget and a page size from 1 to 50,000.")
    if args.workers < 0 or not 1 <= args.threads_per_worker <= MAX_WORKERS:
        p.error("Use a nonnegative process ceiling and 1–64 threads per process.")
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
    print(json.dumps(run_processes(args.workspace, jobs, args.workers or None, args.threads_per_worker,
                                   args.pages, args.page_size, args.recheck_blocked), indent=2))


if __name__ == "__main__":
    main()
