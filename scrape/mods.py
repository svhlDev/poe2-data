#!/usr/bin/env python3
"""Build a faithful, representative weapon/armour/jewellery mod set from poe2db
class pages. poe2db's full affix tables are nested and not cleanly tabular, so
we harvest the real modifier rows it exposes (data-hover -> Mods) on each class
page, dedupe by generic text, and structure them into the mods schema.

Not exhaustive (spec section 7 allows this); every value shown is taken
verbatim from poe2db, never fabricated.
"""
import re

from bs4 import BeautifulSoup

from fetch import get
from gems import norm, slugify

# class page slug -> (domain, item_class label)
CLASS_PAGES = {
    "Spears": ("weapon", "Spear"),
    "Quarterstaves": ("weapon", "Quarterstaff"),
    "One_Hand_Maces": ("weapon", "One Hand Mace"),
    "Two_Hand_Maces": ("weapon", "Two Hand Mace"),
    "Bows": ("weapon", "Bow"),
    "Crossbows": ("weapon", "Crossbow"),
    "Wands": ("weapon", "Wand"),
    "Sceptres": ("weapon", "Sceptre"),
    "Staves": ("weapon", "Staff"),
    "Flails": ("weapon", "Flail"),
    "Daggers": ("weapon", "Dagger"),
    "Crossbow": ("weapon", "Crossbow"),
    "Body_Armours": ("armour", "Body Armour"),
    "Helmets": ("armour", "Helmet"),
    "Gloves": ("armour", "Gloves"),
    "Boots": ("armour", "Boots"),
    "Shields": ("armour", "Shield"),
    "Foci": ("armour", "Focus"),
    "Quivers": ("armour", "Quiver"),
    "Amulets": ("jewellery", "Amulet"),
    "Rings": ("jewellery", "Ring"),
    "Belts": ("jewellery", "Belt"),
}

SUFFIX_HINTS = ("Resistance", "increased Attack Speed", "increased Cast Speed",
                "increased Critical", "reduced Attribute", "to Strength",
                "to Dexterity", "to Intelligence", "to all Attributes",
                "increased Accuracy", "Life Leech", "Mana Leech",
                "increased Light Radius", "reduced Attribute Requirements",
                "Thorns", "increased Stun", "to Accuracy Rating")


def _generic(text):
    """Mod text with numeric ranges/values replaced by '#'."""
    t = re.sub(r"\(\s*-?\d[\d.]*\s*-\s*-?\d[\d.]*\s*\)", "#", text)
    t = re.sub(r"(?<![\w])-?\d+\.?\d*", "#", t)
    t = t.replace("# %", "#%").replace("#  #", "# #")
    return norm(t)


def _values(text):
    """Ordered [min,max] pairs for each number/range in the text."""
    out = []
    for m in re.finditer(r"\(\s*(-?\d[\d.]*)\s*-\s*(-?\d[\d.]*)\s*\)|(-?\d+\.?\d*)", text):
        if m.group(1) is not None:
            out.append([float(m.group(1)), float(m.group(2))])
        else:
            n = float(m.group(3))
            out.append([n, n])
    return out


def _affix(generic):
    return "suffix" if any(h in generic for h in SUFFIX_HINTS) else "prefix"


def _tags(generic):
    g = generic.lower()
    tags = []
    for kw in ("physical", "fire", "cold", "lightning", "chaos"):
        if kw in g:
            tags.append(kw)
    if "attack" in g or "weapon" in g:
        tags.append("attack")
    if "spell" in g or "cast" in g:
        tags.append("caster")
    if "life" in g or "mana" in g or "energy shield" in g or "armour" in g or "evasion" in g:
        tags.append("defence")
    if "resistance" in g:
        tags.append("resistance")
    return tags or ["generic"]


def _group(generic):
    g = generic.lower()
    table = [
        ("increased physical damage", "PhysicalDamage"),
        ("adds # to # physical", "PhysicalDamageAdded"),
        ("adds # to # fire", "FireDamageAdded"),
        ("adds # to # cold", "ColdDamageAdded"),
        ("adds # to # lightning", "LightningDamageAdded"),
        ("fire resistance", "FireResistance"),
        ("cold resistance", "ColdResistance"),
        ("lightning resistance", "LightningResistance"),
        ("chaos resistance", "ChaosResistance"),
        ("all elemental resistances", "AllElementalResistance"),
        ("maximum life", "Life"),
        ("maximum mana", "Mana"),
        ("maximum energy shield", "EnergyShield"),
        ("increased attack speed", "AttackSpeed"),
        ("increased cast speed", "CastSpeed"),
        ("critical", "Critical"),
        ("accuracy", "Accuracy"),
        ("armour", "Armour"),
        ("evasion", "Evasion"),
        ("attribute requirements", "AttributeRequirements"),
    ]
    for needle, grp in table:
        if needle in g:
            return grp
    return "".join(w.capitalize() for w in re.findall(r"[a-z]+", g)[:3]) or "Misc"


def _harvest_row(icon):
    """From a Mods info-icon, return (generic, raw_text, values, tags, internal)."""
    dh = icon.get("data-hover", "")
    m = re.search(r"Mods(?:%2F|/)([A-Za-z0-9]+)", dh)
    internal = m.group(1) if m else ""
    td = icon.find_parent("td")
    if td is None:
        return None
    # capture tag badges, then strip tag/icon chrome from the text
    tags = [b.get("data-tag") for b in td.select(".float-end .badge[data-tag]")
            if b.get("data-tag")]
    work = BeautifulSoup(str(td), "html.parser")
    for junk in work.select(".float-end, .fa-info-circle, .badge"):
        junk.decompose()
    # values from the mod-value spans (ranges), in order
    raw = norm(work.get_text(" ", strip=True))
    if not raw or not re.search(r"[A-Za-z]", raw):
        return None
    values = _values(raw)
    return _generic(raw), raw, values, tags, internal


def build_all():
    """Return ({domain: [records]}, index_list)."""
    by_domain = {}
    seen = {}  # (domain, generic) -> record
    for slug, (domain, klass) in CLASS_PAGES.items():
        try:
            html = get("https://poe2db.tw/us/" + slug)
        except Exception:
            continue
        s = BeautifulSoup(html, "html.parser")
        for icon in s.select("span.fa-info-circle[data-hover*=Mods]"):
            row = _harvest_row(icon)
            if not row:
                continue
            generic, raw, values, tags, internal = row
            if len(generic) < 4:
                continue
            key = (domain, generic)
            if key in seen:
                if klass not in seen[key]["applies_to"]:
                    seen[key]["applies_to"].append(klass)
                continue
            affix = "suffix" if "Suffix" in internal else (
                "prefix" if "Prefix" in internal else _affix(generic))
            rec = {
                "id": f"{slugify(generic)}-{domain}"[:80],
                "name": generic,
                "affix": affix,
                "domain": domain,
                "applies_to": [klass],
                "group": _group(generic),
                "tags": tags or _tags(generic),
                "internal_id": internal,
                "tiers": [{"tier": 1, "ilvl": 0, "values": values, "text": generic}],
                "source": "https://poe2db.tw/us/" + slug,
                "patch": "0.5.2",
            }
            seen[key] = rec
            by_domain.setdefault(domain, []).append(rec)

    # ensure unique ids within domain
    idx = []
    for domain, recs in by_domain.items():
        used = set()
        for r in recs:
            base = r["id"]
            i = 2
            while r["id"] in used:
                r["id"] = f"{base}-{i}"
                i += 1
            used.add(r["id"])
            idx.append({"id": r["id"], "name": r["name"], "affix": r["affix"],
                        "domain": domain, "applies_to": r["applies_to"],
                        "path": f"mods/{domain}.json"})
    return by_domain, idx


if __name__ == "__main__":
    import json
    bd, idx = build_all()
    for d, recs in bd.items():
        print(d, len(recs))
    print("total", len(idx))
    print(json.dumps(bd.get("weapon", [])[:2], indent=2, ensure_ascii=False))
