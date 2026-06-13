#!/usr/bin/env python3
"""Build all repo datasets from the local poe2db cache.

Reads cached pages (scrape/_cache) + the list manifests (gem_list.json,
unique_list.json) and writes per-entity JSON files + _index.json files into
the repo, then updates manifest.json counts. Idempotent.
"""
import json
import os

import gems as G
import uniques as U
import bases as B
import socketables as S
import mods as M

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)


def w(path, obj):
    full = os.path.join(REPO, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")


def load(name):
    return json.load(open(os.path.join(HERE, name), encoding="utf-8"))


# ---------------------------------------------------------------- gems
def build_gems():
    lst = load("gem_list.json")
    idx, seen, skipped = [], set(), 0
    for g in lst:
        try:
            rec = G.parse_detail(g["name"])
        except Exception:
            rec = None
        if not rec or not rec.get("id"):
            skipped += 1
            continue
        if rec["id"] in seen:
            continue
        seen.add(rec["id"])
        sub = "skills" if rec["type"] == "skill" else "supports"
        path = f"gems/{sub}/{rec['id']}.json"
        w(path, rec)
        idx.append({"id": rec["id"], "name": rec["name"], "slug": rec["id"],
                    "type": rec["type"], "tags": rec.get("tags", []), "path": path})
    idx.sort(key=lambda e: (e["type"], e["id"]))
    w("gems/_index.json", idx)
    print(f"gems: {len(idx)} written, {skipped} skipped")
    return len(idx)


# ---------------------------------------------------------------- uniques
def build_uniques(base_slugs):
    lst = load("unique_list.json")
    idx, seen, base_names = [], set(), set()
    for u in lst:
        try:
            rec = U.parse_detail(u["url"])
        except Exception:
            rec = None
        if not rec or not rec.get("id"):
            continue
        if rec["id"] in seen:
            continue
        seen.add(rec["id"])
        if rec.get("base_name"):
            base_names.add(rec["base_name"])
        if rec.get("base") and rec["base"] not in base_slugs:
            rec["base_absent"] = True
        path = f"uniques/{rec['id']}.json"
        w(path, rec)
        idx.append({"id": rec["id"], "name": rec["name"], "slug": rec["id"],
                    "base": rec.get("base", ""), "item_class": rec.get("item_class", ""),
                    "path": path})
    idx.sort(key=lambda e: e["id"])
    w("uniques/_index.json", idx)
    print(f"uniques: {len(idx)} written")
    # rewrite base_absent now that we may know more bases (handled by caller order)
    return len(idx), base_names


# ---------------------------------------------------------------- bases
def build_bases(names):
    idx, seen = [], set()
    slugs = set()
    for name in sorted(names):
        try:
            rec = B.parse_detail(name)
        except Exception:
            rec = None
        if not rec or not rec.get("id") or not rec.get("item_class"):
            continue
        if rec["id"] in seen:
            continue
        seen.add(rec["id"])
        slugs.add(rec["id"])
        path = f"bases/{rec['id']}.json"
        w(path, rec)
        idx.append({"id": rec["id"], "name": rec["name"], "slug": rec["id"],
                    "item_class": rec.get("item_class", ""), "path": path})
    idx.sort(key=lambda e: e["id"])
    w("bases/_index.json", idx)
    print(f"bases: {len(idx)} written")
    return len(idx), slugs


# ---------------------------------------------------------------- socketables
def build_socketables(names):
    idx, seen = [], set()
    for name in sorted(names):
        try:
            rec = S.parse_detail(name)
        except Exception:
            rec = None
        if not rec or not rec.get("id") or not rec.get("effects_by_slot"):
            continue
        if rec["id"] in seen:
            continue
        seen.add(rec["id"])
        path = f"socketables/{rec['id']}.json"
        w(path, rec)
        idx.append({"id": rec["id"], "name": rec["name"], "slug": rec["id"],
                    "type": rec["type"], "path": path})
    idx.sort(key=lambda e: e["id"])
    w("socketables/_index.json", idx)
    print(f"socketables: {len(idx)} written")
    return len(idx)


# ---------------------------------------------------------------- mods
def build_mods():
    by_domain, idx = M.build_all()
    for domain, recs in by_domain.items():
        w(f"mods/{domain}.json", recs)
    idx.sort(key=lambda e: (e["domain"], e["id"]))
    w("mods/_index.json", idx)
    print(f"mods: {len(idx)} records across {len(by_domain)} domains")
    return len(idx)


# ---------------------------------------------------------------- manifest
def update_counts(counts):
    mp = os.path.join(REPO, "manifest.json")
    m = json.load(open(mp, encoding="utf-8"))
    for k, v in counts.items():
        if k in m["datasets"] and "count" in m["datasets"][k]:
            m["datasets"][k]["count"] = v
    m["updated"] = "2026-06-12"
    with open(mp, "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("manifest counts:", counts)


# a few staple bases to guarantee coverage beyond what uniques reference
CURATED_BASES = [
    "Long Quarterstaff", "Crackling Quarterstaff", "Slim Spear", "Bombard Crossbow",
    "Recurve Bow", "Attuned Wand", "Siphoning Wand", "Lead Sceptre",
    "Ironwood Crossbow", "Forlorn Crossbow",
]


def build_league():
    """Curated league/endgame records for the current patch (0.5.2)."""
    from league import RECORDS
    idx = []
    for rec in RECORDS:
        path = f"league/{rec['id']}.json"
        w(path, rec)
        idx.append({"id": rec["id"], "name": rec["name"], "slug": rec["id"],
                    "type": rec["type"], "path": path})
    idx.sort(key=lambda e: e["id"])
    w("league/_index.json", idx)
    print(f"league: {len(idx)} written")
    return len(idx)


def run(which="all"):
    counts = {}
    if which in ("all", "gems"):
        counts["gems"] = build_gems()
    if which in ("all", "uniques", "bases"):
        # pass 1: parse uniques to learn which bases they reference
        _, base_names = build_uniques(set())
        base_names |= set(CURATED_BASES)
        bc, base_slugs = build_bases(base_names)
        counts["bases"] = bc
        # pass 2: now flag base_absent correctly against real bases
        uc, _ = build_uniques(base_slugs)
        counts["uniques"] = uc
    if which in ("all", "socketables"):
        names = load("socketable_list.json")
        counts["socketables"] = build_socketables(names)
    if which in ("all", "mods"):
        counts["mods"] = build_mods()
    if which in ("all", "league"):
        counts["league"] = build_league()
    update_counts(counts)
    print("DONE", counts)
    return counts


if __name__ == "__main__":
    import sys
    run(sys.argv[1] if len(sys.argv) > 1 else "all")
