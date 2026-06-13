#!/usr/bin/env python3
"""Politely pre-fetch every gem detail page into the local cache.

Reads gem_list.json (produced by gems.parse_index) and fetches each detail
URL through fetch.get (rate-limited + cached). Logs progress; tolerates 404s.
Re-running is free for already-cached pages.
"""
import json
import os

from fetch import get

HERE = os.path.dirname(os.path.abspath(__file__))
lst = json.load(open(os.path.join(HERE, "gem_list.json"), encoding="utf-8"))

ok = miss = 0
for i, g in enumerate(lst, 1):
    try:
        get(g["url"])
        ok += 1
    except Exception as e:  # 404s etc. -> skip, keep going
        miss += 1
        print(f"  MISS {g['name']}: {e}")
    if i % 50 == 0:
        print(f"[{i}/{len(lst)}] ok={ok} miss={miss}", flush=True)
print(f"DONE: ok={ok} miss={miss} total={len(lst)}")
