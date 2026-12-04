#!/usr/bin/env python3
"""search_dbt_docs.py - Search dbt full docs for keywords and return matching page URLs.

Cross-platform (Windows / macOS / Linux) Python port of search-dbt-docs.sh, added
during the Antigravity migration so the search also works where bash/awk are not
available (e.g. Windows PowerShell). Behaviour mirrors the bash script:

  * downloads https://docs.getdbt.com/llms-full.txt into a 24h cache
    ($XDG_CACHE_HOME or ~/.cache)/dbt-docs/llms-full.txt
  * a page starts at a line `---` followed by a `### ` header; the first
    docs.getdbt.com link after the header is the page URL
  * prints each page URL whose content contains ANY keyword (case-insensitive)

Usage:
    python search_dbt_docs.py <keyword> [keyword2] ... [--fresh]
    python search_dbt_docs.py --file path/to/llms-full.txt <keyword>   # offline / testing
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

FULL_URL = "https://docs.getdbt.com/llms-full.txt"
CACHE_MAX_AGE = 86400  # 24 hours in seconds

PAREN_URL_RE = re.compile(r"\(https://docs\.getdbt\.com/[^)]+\)")
BARE_URL_RE = re.compile(r"https://docs\.getdbt\.com/[^ \t\n\])]+")


def cache_file() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "dbt-docs" / "llms-full.txt"


def ensure_download(path: Path, fresh: bool) -> None:
    need = fresh or not path.is_file() or (time.time() - path.stat().st_mtime) > CACHE_MAX_AGE
    if not need:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    print("Downloading dbt docs...", file=sys.stderr)
    with urllib.request.urlopen(FULL_URL, timeout=120) as resp:  # noqa: S310 (fixed https URL)
        path.write_bytes(resp.read())
    print(f"Cached at: {path}", file=sys.stderr)


def search(lines, keywords: list[str]) -> list[str]:
    """Line-for-line port of the awk program in search-dbt-docs.sh."""
    kws = [k.lower() for k in keywords]
    current_url = ""
    in_new_page = 0
    seen: set[str] = set()
    urls: list[str] = []
    for raw in lines:
        line = raw.rstrip("\n").rstrip("\r")
        if line == "---":                      # /^---$/ { in_new_page = 1; next }
            in_new_page = 1
            continue
        if in_new_page and line.startswith("### "):
            in_new_page = 2
            continue
        if in_new_page == 2 and "docs.getdbt.com" in line:
            m = PAREN_URL_RE.search(line)
            if m:
                current_url = m.group(0)[1:-1]
                in_new_page = 0
            else:
                m = BARE_URL_RE.search(line)
                if m:
                    current_url = m.group(0)
                    in_new_page = 0
        if not current_url:
            continue
        low = line.lower()
        for kw in kws:
            if kw in low:
                if current_url not in seen:
                    seen.add(current_url)
                    urls.append(current_url)
                break
    return urls


def main() -> int:
    ap = argparse.ArgumentParser(description="Search dbt documentation for keywords and return matching page URLs.")
    ap.add_argument("keywords", nargs="+")
    ap.add_argument("-f", "--fresh", action="store_true", help="Force fresh download (ignore cache)")
    ap.add_argument("--file", help="Search this local llms-full.txt instead of the cached download")
    args = ap.parse_args()

    if args.file:
        path = Path(args.file)
    else:
        path = cache_file()
        ensure_download(path, args.fresh)

    print(f"Searching for: {' '.join(args.keywords)}\n", file=sys.stderr)
    with path.open(encoding="utf-8", errors="replace") as fh:
        results = search(fh, args.keywords)
    if not results:
        print("No matches found.")
        return 0
    print("\n".join(results))
    print(f"\nFound {len(results)} matching page(s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
