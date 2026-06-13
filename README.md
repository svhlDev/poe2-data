# PoE2 Data Repo — Design Spec

A public GitHub repository that acts as a structured, queryable JSON store of Path of Exile 2 game
data. It exists so an assistant (or any tool) can fetch *exactly the slice it needs*, live, via
`raw.githubusercontent.com`, parse it precisely, and never depend on a stale in-memory copy.

This file is the source of truth for the repo's layout and schemas. It should live in the repo as
`README.md` (or `docs/SPEC.md`). Populating agents and future maintainers follow it.

---

## 1. Principles

1. **Small slices, fetched on demand.** One entity per file wherever the entity count is high
   (gems, uniques, bases). A consumer fetches `gems/skills/arc.json` — a few KB — not a megabyte of
   everything. This is fast and token-cheap.
2. **Manifest-first discovery.** A single root `manifest.json` declares the patch, the schema
   version, every dataset's location, and the path/slug conventions. A consumer reads it once and
   then *constructs* slice paths deterministically — no guessing, no directory crawling.
3. **Predictable slugs.** Paths are derived from names by a fixed rule (below), so a consumer that
   knows an entity's name can build its path without an index lookup. Indexes exist for fuzzy
   matching and browsing, not as a required hop.
4. **One current patch, optionally archived.** The repo represents the current patch; `manifest.json`
   declares which. On a new patch, regenerate. Keep prior snapshots under `archive/<patch>/` only if
   you want history — accuracy for *play* only needs "current".
5. **Facts, with their source.** Every record carries a `source` (the poe2db URL or export it came
   from) and the `patch` it reflects, so anything can be re-verified and staleness is visible.

---

## 2. Repo conventions

- **Visibility:** public (so `raw.githubusercontent.com` serves files without auth).
- **Default branch:** `main`.
- **Encoding:** UTF-8 JSON, pretty-printed with 2-space indent (diff-friendly), one entity per file.
- **Slug rule:** lowercase the name; replace any run of spaces/punctuation with a single hyphen;
  strip leading/trailing hyphens. Examples: `Orb of Storms` → `orb-of-storms`, `Arc` → `arc`,
  `The Catha's Balance` → `the-cathas-balance`. Record this exact rule in the manifest so consumers
  reproduce it.
- **IDs & cross-references:** every record's `id` is its slug. References between datasets use the
  target's slug (a unique's `base` is a base slug; a gem lists tag strings; a mod lists the item
  classes it applies to). This keeps the data relational without a database.
- **Schema version:** `manifest.json.schema_version` is an integer bumped only on a
  backward-incompatible shape change, so a consumer can detect format drift.

---

## 3. Directory layout

```
poe2-data/
├── README.md                      # this spec
├── manifest.json                  # entry point — patch, schema version, dataset map, conventions
├── validate.py                    # invariant checker (see §9)
│
├── gems/
│   ├── _index.json                # [{id,name,slug,type,tags,path}, ...]
│   ├── skills/<slug>.json         # one skill gem per file
│   └── supports/<slug>.json       # one support gem per file
│
├── bases/
│   ├── _index.json                # [{id,name,slug,item_class,path}, ...]
│   └── <slug>.json                # one base item type per file
│
├── mods/
│   ├── _index.json                # [{id,name,affix,domain,applies_to,path}, ...]
│   └── <domain>.json              # array of mod records, grouped by domain (weapon, armour, ...)
│
├── uniques/
│   ├── _index.json                # [{id,name,slug,base,item_class,path}, ...]
│   └── <slug>.json                # one unique item per file
│
├── socketables/
│   ├── _index.json                # [{id,name,slug,type,path}, ...]
│   └── <slug>.json                # one rune / soul core / jewel etc. per file
│
├── ascendancies/                  # optional convenience layer (tree export is authoritative)
│   ├── _index.json                # [{id,class,ascendancy,slug,path}, ...]
│   └── <slug>.json                # one ascendancy + its nodes per file
│
├── passives/
│   └── tree.json                  # pinned snapshot of GGG's official export for this patch
│
├── league/
│   ├── _index.json                # [{id,name,slug,type,path}, ...]
│   └── <slug>.json                # one league/endgame mechanic per file
│
└── archive/                       # optional: archive/<patch>/ snapshots of prior patches
```

`<domain>` for mods is an open list driven by the manifest — start with `weapon`, `armour`,
`jewellery`, `flask`, `charm`, `jewel`, `waystone`, and add what poe2db actually exposes.

---

## 4. The manifest (`manifest.json`)

The entry point. A consumer fetches this first and derives everything else from it.

```json
{
  "repo": "poe2-data",
  "patch": "0.5.0",
  "patch_name": "Return of the Ancients",
  "schema_version": 1,
  "updated": "2026-06-10",
  "base_raw_url": "https://raw.githubusercontent.com/OWNER/poe2-data/main/",
  "slug_rule": "lowercase; each run of spaces/punctuation -> single hyphen; trim hyphens. 'Orb of Storms' -> 'orb-of-storms'",
  "datasets": {
    "gems": {
      "index": "gems/_index.json",
      "skill_path": "gems/skills/{slug}.json",
      "support_path": "gems/supports/{slug}.json",
      "count": 0
    },
    "bases":       { "index": "bases/_index.json",       "path": "bases/{slug}.json",        "count": 0 },
    "mods":        { "index": "mods/_index.json",        "domain_path": "mods/{domain}.json",
                     "domains": ["weapon","armour","jewellery","flask","charm","jewel","waystone"], "count": 0 },
    "uniques":     { "index": "uniques/_index.json",     "path": "uniques/{slug}.json",      "count": 0 },
    "socketables": { "index": "socketables/_index.json", "path": "socketables/{slug}.json",  "count": 0 },
    "ascendancies":{ "index": "ascendancies/_index.json","path": "ascendancies/{slug}.json", "count": 0 },
    "passives":    { "tree": "passives/tree.json",
                     "source": "grindinggear/poe2-skilltree-export",
                     "pinned_commit": "FILL_AT_POPULATION" },
    "league":      { "index": "league/_index.json",      "path": "league/{slug}.json",       "count": 0 }
  }
}
```

Fill `OWNER`, `pinned_commit`, and each `count` during population. Bump `updated` and `patch` on
every refresh.

---

## 5. Per-dataset schemas

Field lists below are the container shape. The *exact* PoE2 field set for each entity is whatever
poe2db exposes for the current patch — confirm against the live page while populating, and keep the
record faithful to what's actually there. Treat these as the skeleton, not a cap.

### 5.1 Skill gem — `gems/skills/<slug>.json`

```json
{
  "id": "arc",
  "name": "Arc",
  "type": "skill",
  "tags": ["Lightning", "Spell", "Chaining"],
  "attribute": "int",
  "required_level": 1,
  "cost": { "resource": "mana", "amount": 0 },
  "cast_time": 0.0,
  "base_stats": { "added_lightning_min": 0, "added_lightning_max": 0, "damage_effectiveness": 0 },
  "quality_bonus": "",
  "level_progression": [],
  "description": "",
  "source": "https://poe2db.tw/us/Arc",
  "patch": "0.5.0"
}
```

`level_progression` can be large; include it only if useful, or summarize key levels, to keep the
file small. `tags` are load-bearing — they're how a consumer decides what scales the skill.

### 5.2 Support gem — `gems/supports/<slug>.json`

```json
{
  "id": "...",
  "name": "...",
  "type": "support",
  "tags": ["..."],
  "attribute": "int|str|dex|none",
  "required_level": 0,
  "cost_multiplier_or_spirit": "",
  "stat_modifiers": ["x% more ...", "adds ... to ..."],
  "applicable_to": ["tags or skill types it can support"],
  "restrictions": ["..."],
  "source": "...",
  "patch": "0.5.0"
}
```

### 5.3 Base item — `bases/<slug>.json`

```json
{
  "id": "...",
  "name": "...",
  "item_class": "Spear",
  "subtype": "martial weapon",
  "required_level": 0,
  "requirements": { "str": 0, "dex": 0, "int": 0 },
  "implicit": ["..."],
  "base_stats": { "phys_min": 0, "phys_max": 0, "crit": 0, "attacks_per_second": 0 },
  "tags": ["..."],
  "drop_level": 0,
  "source": "...",
  "patch": "0.5.0"
}
```

`base_stats` is class-specific: weapons carry damage/crit/speed; armour carries armour/evasion/ES;
flasks carry charges/recovery. Keep whatever poe2db lists for that class.

### 5.4 Mods — `mods/<domain>.json` (array)

```json
[
  {
    "id": "increased-physical-damage-weapon",
    "name": "Increased Physical Damage (local)",
    "affix": "prefix",
    "domain": "weapon",
    "applies_to": ["Spear", "Quarterstaff", "..."],
    "group": "PhysicalDamage",
    "tags": ["physical", "attack"],
    "tiers": [
      { "tier": 1, "ilvl": 0, "values": [[0, 0]], "text": "#% increased Physical Damage" }
    ],
    "source": "...",
    "patch": "0.5.0"
  }
]
```

`group` marks mutual exclusivity (one mod per group per item); `applies_to` and `tags` let a
consumer reason about what can roll where. Tier `values` are arrays of `[min, max]` per number in
the text.

### 5.5 Unique item — `uniques/<slug>.json`

```json
{
  "id": "snakebite",
  "name": "Snakebite",
  "base": "<base-slug>",
  "item_class": "Gloves",
  "required_level": 0,
  "implicit": ["..."],
  "explicit": ["fixed/ranged unique mod text, with ranges as [min,max] where applicable"],
  "notable_interactions": "",
  "flavour": "",
  "source": "...",
  "patch": "0.5.0"
}
```

`notable_interactions` is an optional curated note — the kind of "this is *why* the item matters"
line that's useful when an item is a build linchpin. Keep it factual.

### 5.6 Socketable — `socketables/<slug>.json`

```json
{
  "id": "...",
  "name": "...",
  "type": "rune|soul-core|jewel",
  "effects_by_slot": { "weapon": "...", "armour": "...", "martial_weapon": "..." },
  "stats": ["..."],
  "source": "...",
  "patch": "0.5.0"
}
```

Runes/cores frequently give different effects depending on the gear they're socketed into — capture
that in `effects_by_slot`.

### 5.7 Ascendancy — `ascendancies/<slug>.json` (optional)

```json
{
  "id": "spirit-walker",
  "class": "Huntress",
  "ascendancy": "Spirit Walker",
  "nodes": [
    { "id": "...", "name": "...", "type": "notable|small", "stats": ["..."], "requires": "" }
  ],
  "source": "official tree export / poe2db",
  "patch": "0.5.0"
}
```

The official tree export is authoritative for node existence and stats. This file is a curated,
human-readable convenience layer — keep it in sync or omit it rather than letting it contradict the
export.

### 5.8 League / endgame mechanic — `league/<slug>.json`

```json
{
  "id": "...",
  "name": "...",
  "type": "league mechanic|endgame system",
  "summary": "",
  "rules": ["..."],
  "rewards": ["..."],
  "interactions": ["..."],
  "source": "...",
  "patch": "0.5.0"
}
```

### 5.9 Passive tree — `passives/tree.json`

A pinned snapshot of GGG's official `poe2-skilltree-export` for this patch (record the exact commit
in the manifest's `passives.pinned_commit`). Don't transform it — store it as-exported so its
structure matches what consumers already expect from the official source. Refresh it when the export
updates for a new patch.

### 5.10 Index files — `<dataset>/_index.json` (array)

A lightweight catalog for fuzzy matching and browsing. Minimal fields so it stays small:

```json
[
  { "id": "arc", "name": "Arc", "slug": "arc", "type": "skill", "tags": ["Lightning","Spell"], "path": "gems/skills/arc.json" }
]
```

Each dataset's index carries the few fields a consumer needs to *find* the right entity, plus its
`path`. The full record lives in the per-entity file.

---

## 6. Access patterns (how a consumer uses this)

1. **Fetch `manifest.json`** (raw URL). Learn the patch, schema version, dataset paths, the
   `base_raw_url`, and the `slug_rule`.
2. **Direct lookup by name:** slugify the name with `slug_rule`, substitute into the dataset's path
   template (e.g. `gems/skills/{slug}.json`), prepend `base_raw_url`, fetch. One request, exact hit.
3. **Fuzzy lookup / browse:** fetch the dataset's `_index.json`, match on name/tags, follow `path`.
4. **Mods:** fetch the relevant `mods/<domain>.json` for the item category in question rather than
   all mods.
5. **Passives:** fetch `passives/tree.json` (or go straight to the official export); confirm against
   `pinned_commit` if patch-exactness matters.

A consumer should still treat anything it can't find here as "verify live on poe2db" rather than
inventing it.

---

## 7. Population priority

Populate in the order that unblocks the most build work soonest:

1. **gems** — skills and supports. (Seed `arc` and `orb-of-storms` first; they're immediate
   interests and good schema test cases.)
2. **uniques** — the items that enable concepts.
3. **bases** — by the classes builds actually use first (weapons, then armour, then jewellery).
4. **mods** — `weapon` and `armour` domains first; the rest as needed.
5. **socketables** — runes/soul cores/jewels.
6. **league** — the current mechanic(s).
7. **passives/tree.json** — pin the official export.
8. **ascendancies** — optional, only if a curated layer is wanted on top of the export.

The repo does not need to be exhaustive on day one. A solid cache of the common, stable data plus
live poe2db fallback covers everything.

---

## 8. Maintenance (new patch)

On a new patch: bump `manifest.json` `patch`/`patch_name`/`updated`; re-pull changed datasets from
poe2db; re-pin `passives/tree.json` to the new export commit; run `validate.py`; commit. Optionally
copy the outgoing state into `archive/<old-patch>/` first.

---

## 9. Validation invariants (`validate.py`)

A consumer trusts this repo only if it's internally consistent. The checker enforces:

- Every `.json` file parses as valid JSON.
- Every entity file referenced by an `_index.json` `path` exists, and vice versa (no orphans, no
  dangling index entries).
- Every `id` equals the slug of its `name` under `slug_rule` (paths are predictable).
- `manifest.json` `count`s match the number of entity files per dataset.
- Cross-references resolve: each unique's `base` exists in `bases/` (or is flagged as an
  intentionally-absent base); each mod's `domain` is in the manifest's `domains` list.
- `passives.pinned_commit` is set and non-placeholder.

Run it before every commit; a green run is the bar for "the repo is usable".
