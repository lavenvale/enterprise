#!/usr/bin/env python3
"""Fetch fresh public inputs (not historical replay); use your descriptive user agent."""

import argparse
from pathlib import Path
from time import sleep
from urllib.error import URLError
from urllib.request import Request, urlopen

from build_seed import QUARTERS, SOURCES


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--user-agent", required=True, help="Your project name and contact, per SEC fair access")
    a = p.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        path = a.output / (name + ".gz" if name in QUARTERS else name)
        if path.exists():
            continue
        try:
            with urlopen(Request(url, headers={"User-Agent": a.user_agent}), timeout=60) as response:
                payload = response.read()
                headers = f"HTTP/1.1 {response.status}\n" + str(response.headers)
        except URLError as err:
            if name not in {"txse", "nysetx", "nasdaqtx", "ltse"}:
                raise
            headers = f"Optional source unavailable: {err}\n"
        else:
            path.write_bytes(payload)
        (a.output / (name + ".headers")).write_text(headers)
        sleep(0.5)


if __name__ == "__main__":
    main()
