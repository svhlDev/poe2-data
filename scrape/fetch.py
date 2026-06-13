#!/usr/bin/env python3
"""Polite, cached fetcher for poe2db.tw.

- Rate-limits requests (default 1.5s between live fetches).
- Caches every page to scrape/_cache/<sha1>.html so re-runs never re-fetch.
- Sends a descriptive User-Agent identifying this as a personal data cache.

Usage:
    from fetch import get
    html = get("https://poe2db.tw/us/Arc")
"""

import hashlib
import os
import time

import requests

CACHE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_cache")
os.makedirs(CACHE_DIR, exist_ok=True)

UA = "poe2-data personal cache (+https://github.com/svhlDev/poe2-data)"
RATE_SECONDS = 0.9
_last_fetch = [0.0]


def _cache_path(url):
    h = hashlib.sha1(url.encode("utf-8")).hexdigest()
    return os.path.join(CACHE_DIR, h + ".html")


def get(url, force=False):
    """Return page text, from cache when present."""
    cp = _cache_path(url)
    if not force and os.path.isfile(cp):
        with open(cp, "r", encoding="utf-8") as f:
            return f.read()
    # rate limit live requests
    dt = time.time() - _last_fetch[0]
    if dt < RATE_SECONDS:
        time.sleep(RATE_SECONDS - dt)
    r = requests.get(url, headers={"User-Agent": UA}, timeout=30)
    _last_fetch[0] = time.time()
    r.raise_for_status()
    with open(cp, "w", encoding="utf-8") as f:
        f.write(r.text)
    return r.text


if __name__ == "__main__":
    import sys
    print(len(get(sys.argv[1])), "bytes")
