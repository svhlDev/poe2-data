#!/usr/bin/env python3
"""validate.py - invariant checker for the poe2-data repo (SPEC section 9).

Run from the repo root:  python validate.py
Exits non-zero on any failure, printing a clear message per problem.

Invariants enforced (SPEC section 9):
  1. Every .json file parses as valid JSON.
  2. Every entity file referenced by an _index.json `path` exists, and vice
     versa (no orphans, no dangling index entries).
  3. Every per-file entity's `id` equals slug(name) under slug_rule, and the
     slug appears in its file path (paths are predictable).
  4. manifest `count`s match the number of entities per dataset.
  5. Cross-references resolve: each unique's `base` exists in bases/ (or the
     unique is flagged base_absent); each mod's `domain` is in manifest domains.
  6. passives.pinned_commit is set and non-placeholder.
"""

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))

errors = []
warnings = []


def err(msg):
    errors.append(msg)


def warn(msg):
    warnings.append(msg)


def slugify(name):
    """Reproduce the manifest slug_rule.

    lowercase; drop apostrophes/quotes; replace each run of other
    spaces/punctuation with a single hyphen; trim hyphens.
    """
    s = name.lower()
    s = re.sub(r"['’‘`\"]", "", s)      # drop apostrophes / quotes
    s = re.sub(r"[^a-z0-9]+", "-", s)              # runs of other chars -> hyphen
    return s.strip("-")


def load_json(path):
    """Parse a JSON file; record a parse error and return None on failure."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        err(f"JSON parse failed: {rel(path)}: {e}")
        return None


def rel(path):
    return os.path.relpath(path, ROOT).replace("\\", "/")


def all_json_files():
    out = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        # skip VCS and local scrape cache
        dirnames[:] = [d for d in dirnames if d not in (".git", ".cache", "scrape_cache")]
        for fn in filenames:
            if fn.endswith(".json"):
                out.append(os.path.join(dirpath, fn))
    return out


def entity_files(rel_dir):
    """All per-entity .json files directly in rel_dir (excludes _index.json)."""
    d = os.path.join(ROOT, rel_dir)
    if not os.path.isdir(d):
        return []
    return sorted(
        rel_dir + "/" + fn
        for fn in os.listdir(d)
        if fn.endswith(".json") and fn != "_index.json"
    )


# ---------------------------------------------------------------------------
# 1. Every JSON file parses.
# ---------------------------------------------------------------------------
parsed = {}
for p in all_json_files():
    data = load_json(p)
    if data is not None:
        parsed[rel(p)] = data

manifest = parsed.get("manifest.json")
if manifest is None:
    err("manifest.json missing or unparseable")
    print("\n".join(errors))
    sys.exit(1)

datasets = manifest.get("datasets", {})
mod_domains = set(datasets.get("mods", {}).get("domains", []))


def check_index(dataset, idx_rel, disk_dirs):
    """Generic: index paths must match entity files on disk (both ways)."""
    idx = parsed.get(idx_rel)
    if idx is None:
        err(f"[{dataset}] index missing: {idx_rel}")
        return [], set()
    if not isinstance(idx, list):
        err(f"[{dataset}] index is not a JSON array: {idx_rel}")
        return [], set()

    idx_paths = set()
    for e in idx:
        p = e.get("path")
        if not p:
            err(f"[{dataset}] index entry missing 'path': {e.get('id') or e}")
            continue
        idx_paths.add(p)
        if p not in parsed:
            err(f"[{dataset}] dangling index entry -> file missing: {p}")

    disk = set()
    for d in disk_dirs:
        disk.update(entity_files(d))
    for f in disk:
        if f not in idx_paths:
            err(f"[{dataset}] orphan file not in index: {f}")
    return idx, disk


def check_id_slug(dataset, idx, disk):
    """id == slug(name); slug appears in path; name present."""
    for f in sorted(disk):
        rec = parsed.get(f)
        if rec is None:
            continue
        name = rec.get("name")
        rid = rec.get("id")
        if not name or not rid:
            err(f"[{dataset}] {f}: missing id/name")
            continue
        expect = slugify(name)
        if rid != expect:
            err(f"[{dataset}] {f}: id '{rid}' != slug(name) '{expect}'")
        if "/" + rid + ".json" not in "/" + f:
            err(f"[{dataset}] {f}: slug '{rid}' not in filename")


# ---------------------------------------------------------------------------
# gems  (skills + supports)
# ---------------------------------------------------------------------------
g_idx, g_disk = check_index("gems", "gems/_index.json", ["gems/skills", "gems/supports"])
check_id_slug("gems", g_idx, g_disk)
g_count = datasets.get("gems", {}).get("count")
if g_count != len(g_disk):
    err(f"[gems] manifest count {g_count} != entity files {len(g_disk)}")

# ---------------------------------------------------------------------------
# bases / uniques / socketables / ascendancies / league  (one entity per file)
# ---------------------------------------------------------------------------
for ds in ("bases", "uniques", "socketables", "ascendancies", "league"):
    idx, disk = check_index(ds, f"{ds}/_index.json", [ds])
    check_id_slug(ds, idx, disk)
    cnt = datasets.get(ds, {}).get("count")
    if cnt != len(disk):
        err(f"[{ds}] manifest count {cnt} != entity files {len(disk)}")

# ---------------------------------------------------------------------------
# mods  (records grouped into domain array files; no per-slug path)
# ---------------------------------------------------------------------------
mods_idx = parsed.get("mods/_index.json")
mod_records = 0
domain_files_on_disk = set(entity_files("mods"))
referenced_domain_files = set()
seen_ids = set()
if mods_idx is None:
    err("[mods] index missing: mods/_index.json")
elif not isinstance(mods_idx, list):
    err("[mods] index is not a JSON array")
else:
    for e in mods_idx:
        p = e.get("path")
        dom = e.get("domain")
        if dom not in mod_domains:
            err(f"[mods] index entry domain '{dom}' not in manifest domains {sorted(mod_domains)}")
        if not p or p not in parsed:
            err(f"[mods] index entry path missing/dangling: {p}")
        else:
            referenced_domain_files.add(p)
    # validate each domain file's records
    for df in domain_files_on_disk:
        domain = os.path.basename(df)[:-5]  # strip .json
        if domain not in mod_domains:
            err(f"[mods] domain file '{df}' not in manifest domains {sorted(mod_domains)}")
        recs = parsed.get(df)
        if not isinstance(recs, list):
            err(f"[mods] domain file is not a JSON array: {df}")
            continue
        for r in recs:
            mod_records += 1
            rid = r.get("id")
            if not rid:
                err(f"[mods] {df}: record missing id ({r.get('name')})")
            elif rid in seen_ids:
                err(f"[mods] duplicate mod id: {rid}")
            else:
                seen_ids.add(rid)
            if r.get("domain") != domain:
                err(f"[mods] {df}: record '{rid}' domain '{r.get('domain')}' != file domain '{domain}'")
    # orphan domain files (present but no index entry referencing them)
    for df in domain_files_on_disk:
        if df not in referenced_domain_files and parsed.get(df):
            warn(f"[mods] domain file not referenced by any index entry: {df}")
    # index length should equal total records
    if len(mods_idx) != mod_records:
        err(f"[mods] index entries {len(mods_idx)} != total mod records {mod_records}")

mods_count = datasets.get("mods", {}).get("count")
if mods_count != mod_records:
    err(f"[mods] manifest count {mods_count} != total mod records {mod_records}")

# ---------------------------------------------------------------------------
# cross-references: unique.base resolves to a base, or flagged base_absent
# ---------------------------------------------------------------------------
base_slugs = {os.path.basename(f)[:-5] for f in entity_files("bases")}
for f in entity_files("uniques"):
    rec = parsed.get(f)
    if not rec:
        continue
    base = rec.get("base")
    if not base:
        continue  # no base declared -> nothing to resolve
    if base not in base_slugs and not rec.get("base_absent"):
        err(f"[uniques] {f}: base '{base}' not in bases/ and not flagged base_absent")

# ---------------------------------------------------------------------------
# passives pinned commit set and non-placeholder
# ---------------------------------------------------------------------------
pinned = datasets.get("passives", {}).get("pinned_commit", "")
if not pinned or pinned == "FILL_AT_POPULATION":
    err(f"[passives] pinned_commit not set (got '{pinned}')")
if not os.path.isfile(os.path.join(ROOT, "passives", "tree.json")):
    err("[passives] passives/tree.json missing")

# ---------------------------------------------------------------------------
# report
# ---------------------------------------------------------------------------
for w in warnings:
    print(f"WARN: {w}")
if errors:
    print(f"\nFAIL: {len(errors)} error(s):")
    for e in errors:
        print(f"  - {e}")
    sys.exit(1)
print(f"OK: validate passed ({len(parsed)} JSON files, {len(warnings)} warning(s)).")
sys.exit(0)
