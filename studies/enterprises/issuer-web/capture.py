"""Capture evidence receipts from explicitly reviewed issuer-controlled endpoints."""

from __future__ import annotations

import argparse
import hashlib
import http.client
import ipaddress
import json
import re
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urldefrag, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

from inventory import connect, queue

AGENT = "LavenvaleIssuerEvidence"
LIMIT = 524_288
TAGS = ("official", "investor", "earnings", "news", "history")


class Blocked(ValueError):
    """A review or access boundary prevented collection."""


@dataclass(frozen=True)
class Response:
    status: int
    headers: dict[str, str]
    body: bytes


def hostname(url: str) -> str:
    """Accept only ordinary HTTPS URLs for a reviewed public name."""
    if any(ch.isspace() or ord(ch) < 32 for ch in url):
        raise Blocked("unsafe_url")
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.username or u.password or u.port not in (443, None):
        raise Blocked("unsafe_url")
    host = u.hostname.encode("idna").decode("ascii")
    labels = host.split(".")
    if (
        len(labels) < 2
        or not labels[-1].isalpha()
        or any(not label or label[0] == "-" or label[-1] == "-" or not all(ch.isalnum() or ch == "-" for ch in label) for label in labels)
    ):
        raise Blocked("unsafe_host")
    return host


def request(url: str, limit: int = LIMIT) -> Response:
    """Make a bounded, redirect-free HTTPS GET, pinning a public DNS result."""
    host = hostname(url)
    addresses = sorted({addr[4][0] for addr in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)})
    if not addresses or any(not ipaddress.ip_address(ip).is_global for ip in addresses):
        raise Blocked("nonpublic_address")
    conn = http.client.HTTPSConnection(host, timeout=8)

    # Keep hostname/SNI and TLS verification; connect to the IP that was checked.
    def open_pinned(_address, timeout=None, source_address=None):
        return socket.create_connection((addresses[0], 443), timeout, source_address)

    conn._create_connection = open_pinned
    start = time.monotonic()
    try:
        split = urlsplit(url)
        target = split.path or "/"
        if split.query:
            target += "?" + split.query
        conn.request("GET", target, headers={"User-Agent": AGENT, "Accept-Encoding": "identity"})
        response = conn.getresponse()
        headers: dict[str, str] = {}
        for key, value in response.getheaders():
            key = key.lower()
            headers[key] = headers[key] + "," + value if key in headers else value
        if response.status != 200 or opted_out(headers.get("x-robots-tag", "")):
            return Response(response.status, headers, b"")
        if headers.get("content-encoding", "identity").lower() != "identity":
            raise Blocked("unsupported_encoding")
        if headers.get("content-length", "").isnumeric() and int(headers["content-length"]) > limit:
            raise Blocked("exceeds_byte_limit")
        chunks, size = [], 0
        while True:
            if time.monotonic() - start > 20:
                raise Blocked("request_deadline")
            part = response.read1(min(65_536, limit + 1 - size))
            if not part:
                return Response(response.status, headers, b"".join(chunks))
            chunks.append(part)
            size += len(part)
            if size > limit:
                raise Blocked("exceeds_byte_limit")
    finally:
        conn.close()


def opted_out(value: str) -> bool:
    """Treat noindex, noarchive, and AI-use opt-outs as do-not-collect."""
    tokens = set(re.findall(r"[a-z0-9_-]+", value.lower()))
    return bool(tokens & {"none", "noindex", "noarchive", "noai", "notrain", "noimageai", "noimageindex"})


class Page(HTMLParser):
    """Read titles and public anchors without storing page bodies."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title: list[str] = []
        self.links: list[tuple[str, str]] = []
        self.no_collect = False
        self.in_title = False
        self.anchor: tuple[str, list[str]] | None = None

    def handle_starttag(self, tag, attrs):
        data = {key: val or "" for key, val in attrs}
        if tag == "title":
            self.in_title = True
        elif tag == "a" and data.get("href"):
            self.anchor = data["href"], []
        elif tag == "meta" and data.get("name", "").lower() in {"robots", AGENT.lower()}:
            self.no_collect |= opted_out(data.get("content", ""))

    def handle_data(self, data):
        if self.in_title:
            self.title.append(data[:300])
        if self.anchor is not None:
            self.anchor[1].append(data[:250])

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "a" and self.anchor is not None:
            href, text = self.anchor
            self.links.append((href, " ".join(" ".join(text).split())[:240]))
            self.anchor = None


def disallowed_patterns(lines: list[str]) -> list[str]:
    """Return pattern rules stdlib robots matching cannot reliably interpret.

    Deliberately errs toward holding such URLs, including when more than one
    agent group could apply. Nonpattern rules still honor the robots parser.
    """
    patterns = []
    for line in lines:
        directive, _, raw = line.partition("#")[0].partition(":")
        value = raw.strip()
        if directive.strip().lower() == "disallow" and ("*" in value or value.endswith("$")):
            patterns.append(value)
    return patterns


def pattern_denies(patterns: list[str], url: str) -> bool:
    """Fail closed when a wildcard publisher rule could forbid this request."""
    split = urlsplit(url)
    target = unquote(split.path or "/") + (("?" + unquote(split.query)) if split.query else "")
    for pattern in patterns:
        anchored = pattern.endswith("$")
        decoded = unquote(pattern.removesuffix("$"))
        expression = ".*".join(re.escape(chunk) for chunk in decoded.split("*"))
        if re.match(expression + ("$" if anchored else ""), target):
            return True
    return False


class Collector:
    """Apply bounded per-host rate and robots rules before recording receipts."""

    def __init__(self, fetch: Callable[[str, int], Response] = request, delay: float = 2.0):
        self.fetch = fetch
        self.delay = max(2.0, delay)
        self.wait_until: dict[str, float] = {}
        self.rules: dict[str, RobotFileParser] = {}
        self.patterns: dict[str, list[str]] = {}
        self.disabled: dict[str, str] = {}

    def send(self, url: str, limit: int = LIMIT, delay: float | None = None) -> Response:
        host = hostname(url)
        if host in self.disabled:
            raise Blocked(self.disabled[host])
        time.sleep(max(0.0, self.wait_until.get(host, 0.0) - time.monotonic()))
        try:
            result = self.fetch(url, limit)
            if result.status in (429, 503) or "retry-after" in result.headers:
                self.disabled[host] = "publisher_backoff"
                raise Blocked("publisher_backoff")
            return result
        finally:
            self.wait_until[host] = time.monotonic() + max(self.delay, delay or 0.0)

    def robots(self, host: str) -> RobotFileParser:
        if host not in self.rules:
            url = f"https://{host}/robots.txt"
            response = self.send(url, 512_000)
            rules = RobotFileParser(url)
            if response.status in (404, 410):
                rules.parse([])
                rules.allow_all = True
            elif response.status == 200 and not opted_out(response.headers.get("x-robots-tag", "")):
                if "html" in response.headers.get("content-type", "").lower():
                    self.disabled[host] = "robots_unconfirmed"
                    raise Blocked("robots_unconfirmed")
                lines = response.body.decode("utf-8-sig", errors="strict").splitlines()
                self.patterns[host] = disallowed_patterns(lines)
                rules.parse(lines)
            else:
                self.disabled[host] = "robots_unconfirmed"
                raise Blocked("robots_unconfirmed")
            self.rules[host] = rules
        return self.rules[host]

    def inspect(self, url: str) -> tuple[str, dict]:
        """Return provenance or a classified no-capture result for one reviewed URL."""
        try:
            host = hostname(url)
            rules = self.robots(host)
            if not rules.can_fetch(AGENT, url) or pattern_denies(self.patterns.get(host, []), url):
                raise Blocked("robots_disallowed")
            delay = rules.crawl_delay(AGENT) or 0
            rate = rules.request_rate(AGENT)
            if rate and rate.requests:
                delay = max(delay, rate.seconds / rate.requests)
            if delay > 45:
                raise Blocked("publisher_delay_exceeds_budget")
            self.wait_until[host] = (
                max(self.wait_until.get(host, 0.0), time.monotonic() + delay) if delay else self.wait_until.get(host, 0.0)
            )
            response = self.send(url, delay=delay)
            if opted_out(response.headers.get("x-robots-tag", "")):
                raise Blocked("publisher_opt_out")
            if response.status in (401, 403):
                raise Blocked("access_restricted")
            if 300 <= response.status < 400:
                raise Blocked("redirect_requires_review")
            if response.status != 200:
                return f"http_{response.status}", {}
            content_type = response.headers.get("content-type", "").lower()
            details = {"media_type": content_type, "bytes": len(response.body), "sha256": hashlib.sha256(response.body).hexdigest()}
            for key in ("last-modified", "etag"):
                if response.headers.get(key):
                    details[key] = response.headers[key][:500]
            if "text/html" in content_type:
                page = Page()
                page.feed(response.body.decode("utf-8", errors="replace"))
                if page.no_collect:
                    raise Blocked("publisher_opt_out")
                links: dict[str, list[str]] = {}
                for candidate, label in page.links:
                    absolute = urldefrag(urljoin(url, candidate))[0]
                    try:
                        if hostname(absolute) != host:
                            continue
                    except ValueError:
                        continue
                    sample = f"{label} {urlsplit(absolute).path}".lower()
                    kinds = [
                        kind
                        for kind, tokens in {
                            "earnings": ("earnings", "quarterly results", "financial results", "annual report"),
                            "investor": ("investor", "financials"),
                            "news": ("news", "press release", "updates"),
                            "history": ("history", "timeline", "milestones", "about us"),
                        }.items()
                        if any(token in sample for token in tokens)
                    ]
                    if kinds:
                        links.setdefault(absolute, kinds)
                    if len(links) >= 30:
                        break
                details.update(title=" ".join(" ".join(page.title).split())[:300], candidate_links=links)
            elif "application/pdf" not in content_type:
                return "unsupported_media", {"media_type": content_type}
            return "captured_receipt", details
        except Blocked as exc:
            return str(exc), {}
        except (OSError, UnicodeError, ValueError, http.client.HTTPException) as exc:
            return "request_or_parse_failed", {"error_type": type(exc).__name__}


def read_reviews(db, path: Path) -> None:
    """Load URLs from a human-verified identity manifest; never derive a domain."""
    rows = json.loads(path.read_text())
    with db:
        for row in rows:
            official = row["official_url"]
            hostname(official)
            evidence = row["identity_evidence"]
            hostname(evidence)
            endpoints = row.get("endpoints", {})
            for kind, url in endpoints.items():
                if kind not in TAGS or kind == "official":
                    raise ValueError(f"Unsupported endpoint category: {kind}")
                hostname(url)
            db.execute(
                "INSERT INTO review VALUES (?,?,?,?) ON CONFLICT(issuer_id) DO UPDATE SET "
                "official_url=excluded.official_url,identity_evidence=excluded.identity_evidence,reviewed_endpoints=excluded.reviewed_endpoints",
                (row["issuer_id"], official, evidence, json.dumps(endpoints, sort_keys=True)),
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--reviewed", type=Path)
    parser.add_argument("--limit", type=int, default=5, help="Maximum number of reviewed issuers per invocation (1–100)")
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--refresh", action="store_true", help="Revisit URLs that already have a receipt")
    args = parser.parse_args()
    if not 1 <= args.limit <= 100 or args.offset < 0:
        parser.error("Use a limit of 1 to 100 and a nonnegative offset")
    with connect(args.database) as db:
        if args.reviewed:
            read_reviews(db, args.reviewed)
        collector = Collector()
        rows = list(queue(db, -1, reviewed_only=True, offset=args.offset))
        touched = 0
        for row in rows:
            changed = False
            for kind, url in {"official": row["official_url"], **json.loads(row["reviewed_endpoints"])}.items():
                args_key = (row["issuer_id"], url, kind)
                if (
                    not args.refresh
                    and db.execute("SELECT 1 FROM capture WHERE issuer_id=? AND url=? AND kind=? LIMIT 1", args_key).fetchone()
                ):
                    continue
                status, details = collector.inspect(url)
                checked_at = datetime.now(UTC).isoformat()
                with db:
                    db.execute(
                        "INSERT INTO capture VALUES (?,?,?,?,?,?)",
                        (*args_key, checked_at, status, json.dumps(details, sort_keys=True)),
                    )
                print(
                    json.dumps(
                        {"issuer_id": row["issuer_id"], "url": url, "kind": kind, "status": status, "checked_at": checked_at, **details}
                    )
                )
                changed = True
            touched += changed
            if touched >= args.limit:
                break


if __name__ == "__main__":
    main()
