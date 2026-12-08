#!/usr/bin/env python3
"""Extract a local PDF to page-marked UTF-8, with a hash-linked review index.

Requires Poppler's pdftotext and pdfinfo. A review hit is not a verified fact.
Run OCR separately on pages with no usable text, then re-extract.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urldefrag

DEFAULT_TERMS = r"\b(?:mergers?|acquisitions?|acquir(?:e[ds]?|ing|er)|divest\w*|spin[- ]?offs?|consolidat\w*|consummat\w*|subsidiar\w*|tender offer|joint ventures?)\b"


def checksum(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def run(argv: list[str], timeout: int) -> bytes:
    return subprocess.run(
        argv, capture_output=True, check=True, timeout=timeout,
        env={**os.environ, "LC_ALL": "C"},
    ).stdout


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--text", type=Path, help="Output .txt (default: PDF basename plus .txt)")
    parser.add_argument("--index", type=Path, help="Optional page metadata JSON; contains no PDF prose")
    parser.add_argument("--source", help="Original document URL for page-level locator links")
    parser.add_argument("--terms", default=DEFAULT_TERMS, help="Case-insensitive review hit regex")
    parser.add_argument("--timeout", type=int, default=180, help="Timeout for each Poppler command")
    args = parser.parse_args()
    pdf = args.pdf.resolve()
    text_path = (args.text or pdf.with_suffix(".txt")).resolve()
    index_path = args.index.resolve() if args.index else None
    destinations = [text_path] + ([index_path] if index_path else [])
    if not pdf.is_file():
        parser.error(f"Input is not a file: {pdf}")
    if pdf in destinations or len(set(destinations)) != len(destinations):
        parser.error("Use distinct paths for the source, text, and index.")
    if any(p.exists() for p in destinations):
        parser.error("Output already exists; pass a new path to preserve it.")
    if args.timeout < 1:
        parser.error("--timeout must be positive.")
    if any(not shutil.which(tool) for tool in ("pdfinfo", "pdftotext")):
        parser.error("Install Poppler (macOS: brew install poppler; Ubuntu: apt install poppler-utils).")
    pattern = re.compile(args.terms, re.IGNORECASE)

    info = run(["pdfinfo", str(pdf)], args.timeout).decode("utf-8", errors="replace")
    page_count = re.search(r"^Pages:\s+(\d+)\s*$", info, re.MULTILINE)
    if not page_count:
        raise ValueError("Could not determine the PDF's page count.")
    total = int(page_count.group(1))
    with TemporaryDirectory() as scratch:
        plain = Path(scratch) / "poppler.txt"
        run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), str(plain)], args.timeout)
        pages = plain.read_text(encoding="utf-8").split("\f")
    if len(pages) == total + 1 and pages[-1] == "":
        pages.pop()
    if len(pages) != total:
        raise ValueError(f"Expected {total} PDF pages, got {len(pages)} text segments.")

    source = urldefrag(args.source).url if args.source else None
    records = []
    with text_path.open("x", encoding="utf-8") as target:
        for n, page in enumerate(pages, 1):
            body = page.strip("\n")
            letters = sum(ch.isalpha() for ch in body)
            hits = sum(1 for _ in pattern.finditer(body))
            target.write(f"===== PDF page {n} of {total} =====\n{body}\n\n")
            records.append({
                "pdf_page": n,
                "source_page": f"{source}#page={n}" if source else None,
                "text_characters": len(body.strip()),
                "term_hits": hits,
                "review_for_ocr": letters < 15,
            })
    if index_path:
        with index_path.open("x", encoding="utf-8") as target:
            json.dump({
                "source": source, "pdf_sha256": checksum(pdf), "page_count": total,
                "review_hit_pages": sum(bool(p["term_hits"]) for p in records),
                "possible_ocr_pages": [p["pdf_page"] for p in records if p["review_for_ocr"]],
                "pages": records,
            }, target, indent=2)
            target.write("\n")
    print(f"Extracted {total} pages; {sum(bool(p['term_hits']) for p in records)} pages match review terms.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, re.error, subprocess.SubprocessError) as error:
        if isinstance(error, subprocess.CalledProcessError) and error.stderr:
            print(error.stderr.decode("utf-8", errors="replace").strip(), file=sys.stderr)
        print(f"Extraction failed: {error}", file=sys.stderr)
        raise SystemExit(2) from error
