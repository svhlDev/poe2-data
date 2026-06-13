#!/usr/bin/env python3
"""Parse poe2db socketable (rune / soul core) detail pages into schema records.

Runes/cores give different effects depending on the gear they're socketed
into; poe2db lists them as "Slot: effect" lines, which we map to
effects_by_slot. A "Bonded" section (soul-core synergy) is captured too.
"""

import re

from bs4 import BeautifulSoup

from fetch import get
from gems import slugify, norm

SLOTS = ["Martial Weapon", "Wand or Staff", "Armour", "Caster Weapon", "Weapon"]


def sock_url(name):
    return "https://poe2db.tw/us/" + name.replace(" ", "_")


def parse_detail(name, html=None):
    url = sock_url(name)
    if html is None:
        html = get(url)
    s = BeautifulSoup(html, "html.parser")
    pop = s.select_one(".newItemPopup")
    if pop is None:
        return None

    names = pop.select(".itemName")
    real = norm(names[0].get_text(" ", strip=True)) if names else name
    lines = [norm(x) for x in pop.get_text("\n", strip=True).split("\n") if norm(x)]

    # collapse "Slot" / ":" / "effect" fragments back into "Slot: effect"
    text = norm(pop.get_text(" ", strip=True))

    effects_by_slot = {}
    bonded = {}
    section = effects_by_slot
    # split on known slot labels, scanning the flat text
    pat = re.compile(r"(Martial Weapon|Wand or Staff|Caster Weapon|Armour|Weapon)\s*:\s*(.*?)(?=(?:Martial Weapon|Wand or Staff|Caster Weapon|Armour|Weapon)\s*:|Bonded\s*:|Place into|Shift|$)")
    pre_bonded = text.split("Bonded")[0]
    post = text[len(pre_bonded):] if "Bonded" in text else ""
    for m in pat.finditer(pre_bonded):
        slot = m.group(1).strip().lower().replace(" ", "_")
        eff = norm(m.group(2)).strip(" ,")
        if eff:
            effects_by_slot.setdefault(slot, eff)
    for m in pat.finditer(post):
        slot = m.group(1).strip().lower().replace(" ", "_")
        eff = norm(m.group(2)).strip(" ,")
        if eff:
            bonded.setdefault(slot, eff)

    stype = "soul-core" if "soul core" in real.lower() else (
        "rune" if "rune" in real.lower() else "socketable")

    req_el = pop.select_one(".requirements")
    req_level = None
    if req_el:
        m = re.search(r"Level\s+(\d+)", req_el.get_text(" ", strip=True))
        if m:
            req_level = int(m.group(1))

    rec = {
        "id": slugify(real),
        "name": real,
        "type": stype,
        "required_level": req_level,
        "effects_by_slot": effects_by_slot,
        "stats": [v for v in effects_by_slot.values()],
        "source": url,
        "patch": "0.5.2",
    }
    if bonded:
        rec["bonded_effects_by_slot"] = bonded
    return rec


if __name__ == "__main__":
    import json, sys
    print(json.dumps(parse_detail(sys.argv[1].replace("_", " ")), indent=2, ensure_ascii=False))
