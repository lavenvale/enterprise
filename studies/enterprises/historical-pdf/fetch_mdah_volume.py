#!/usr/bin/env python3
"""Collect one public MDAH PDF per pass and extract page-marked text locally."""

from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import NamedTemporaryFile
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

BASE = "https://da.mdah.ms.gov/series-files/sos/"
VOLUME = re.compile(r"(?:(s0069)/(R_Book_\d+)|(s1099)/([BP]_Book_\d+(?:-\d+|[A-Z])?))")
MAX_BYTES = 256 * 1024 * 1024
TERMS = r"\b(?:charter|certificate|incorporation|amendment|merger|dissolution)\b"


class NoRedirect(HTTPRedirectHandler):
    """Stop if the public file URL redirects; do not traverse access gates."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def volume_url(volume: str) -> str:
    if not VOLUME.fullmatch(volume):
        raise ValueError("Expected a catalog-listed s0069/R_Book_N or s1099/B_Book_N or P_Book_N.")
    series, name = volume.split("/")
    return f"{BASE}{series}/pdf/{name}.pdf"


def json_write(path: Path, payload: dict) -> None:
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as output:
        partial = Path(output.name)
        json.dump(payload, output, indent=2)
        output.write("\n")
    partial.replace(path)


def blocked_until(error: HTTPError | URLError | ValueError) -> datetime:
    now = datetime.now(UTC)
    delay = now + timedelta(hours=12)
    value = error.headers.get("Retry-After") if isinstance(error, HTTPError) and error.headers else None
    if not value:
        return delay
    try:
        after = (now + timedelta(seconds=int(value))) if value.isdecimal() else parsedate_to_datetime(value)
        return max(delay, after if after.tzinfo else after.replace(tzinfo=UTC))
    except (TypeError, ValueError, OverflowError):
        return delay


def fetch(url: str, target: Path) -> None:
    request = Request(url, headers={"Accept": "application/pdf", "User-Agent": "Lavenvale archive research/1.0"})
    with build_opener(NoRedirect()).open(request, timeout=45) as response, NamedTemporaryFile(
        mode="wb", dir=target.parent, suffix=".partial"
    ) as output:
        length = response.headers.get("Content-Length")
        if length and (not length.isdecimal() or int(length) > MAX_BYTES):
            raise ValueError("Invalid or excessive PDF Content-Length.")
        first = response.read(8)
        if not first.startswith(b"%PDF-"):
            raise ValueError("Response did not start with a PDF header.")
        count = len(first)
        output.write(first)
        for block in iter(lambda: response.read(1024 * 1024), b""):
            count += len(block)
            if count > MAX_BYTES:
                raise ValueError("PDF exceeds the per-volume size limit.")
            output.write(block)
        if length and count != int(length):
            raise ValueError("The PDF ended before its declared byte length.")
        output.flush()
        # Do not expose an incomplete download under its restart filename.
        os.link(output.name, target)


def capture(volume: str, workspace: Path) -> int:
    url = volume_url(volume)
    workspace.mkdir(mode=0o700, parents=True, exist_ok=True)
    cooldown = workspace / "publisher-cooldown.json"
    with (workspace / "collector.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        dest = workspace / volume
        dest.mkdir(mode=0o700, parents=True, exist_ok=True)
        pdf = dest / "source.pdf"
        if not pdf.exists():
            previous = json.loads(cooldown.read_text()) if cooldown.exists() else None
            if previous and datetime.fromisoformat(previous["retry_not_before"]) > datetime.now(UTC):
                print(f"Publisher cooldown: retry no earlier than {previous['retry_not_before']}", file=sys.stderr)
                return 2
            # Record the cooldown before making a request so interruption cannot
            # lead to repeated downloads of the same volume.
            json_write(cooldown, {
                "url": url, "status": "request_started",
                "retry_not_before": (datetime.now(UTC) + timedelta(seconds=10)).isoformat(),
            })
            try:
                fetch(url, pdf)
            except (HTTPError, URLError, ValueError) as error:
                status = (error.code if isinstance(error, HTTPError) else
                          "connection_error" if isinstance(error, URLError) else "invalid_pdf_response")
                json_write(cooldown, {
                    "url": url, "status": status, "retry_not_before": blocked_until(error).isoformat(),
                })
                print(f"MDAH file unavailable ({status}); no PDF retained.", file=sys.stderr)
                return 2
        with pdf.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        text, index = dest / "pages.txt", dest / "index.json"
        if text.is_file() and index.is_file():
            previous = json.loads(index.read_text())
            if previous["pdf_sha256"] == digest and previous["source"] == url:
                print(f"Verified existing {volume}, {previous['page_count']} pages; no download repeated.")
                return 0
        # Preserve incomplete or changed artifacts and write a new run in place.
        if text.exists() or index.exists():
            run = dest / datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
            run.mkdir(mode=0o700)
            text, index = run / "pages.txt", run / "index.json"
        extractor = Path(__file__).with_name("pdf_to_text.py")
        subprocess.run([
            sys.executable, str(extractor), str(pdf), "--text", str(text),
            "--index", str(index), "--source", url, "--terms", TERMS,
        ], check=True)
        print(f"{volume}: {url} (sha256={digest}); text/index are local research artifacts.")
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("volume", help="Exact MDAH catalog series and PDF basename without .pdf")
    parser.add_argument("workspace", type=Path, help="Private output workspace, not a Git checkout")
    args = parser.parse_args()
    try:
        return capture(args.volume, args.workspace)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print(f"Capture stopped: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
