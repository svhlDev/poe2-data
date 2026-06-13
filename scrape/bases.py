#!/usr/bin/env python3
"""Parse poe2db base-item detail pages into schema records."""

import re

from bs4 import BeautifulSoup

from fetch import get
from gems import slugify, norm


def base_url(name):
    return "https://poe2db.tw/us/" + name.replace(" ", "_")


def _req(text):
    out = {}
    for attr, key in (("Str", "str"), ("Dex", "dex"), ("Int", "int")):
        m = re.search(r"(\d+)\s*" + attr, text)
        if m:
            out[key] = int(m.group(1))
    lvl = None
    ml = re.search(r"Level\s+(\d+)", text)
    if ml:
        lvl = int(ml.group(1))
    return lvl, out


def parse_detail(name, html=None):
    url = base_url(name)
    if html is None:
        html = get(url)
    s = BeautifulSoup(html, "html.parser")
    pop = s.select_one(".newItemPopup.NormalPopup") or s.select_one(".newItemPopup")
    if pop is None:
        return None

    names = pop.select(".itemName")
    real = norm(names[0].get_text(" ", strip=True)) if names else name
    props = [norm(d.get_text(" ", strip=True)) for d in pop.select(".property")]
    item_class = props[0] if props else ""

    base_stats = {}
    for p in props[1:]:
        m = re.match(r"(.+?):\s*(.+)$", p)
        if m:
            base_stats[m.group(1).strip()] = m.group(2).strip()

    req_el = pop.select_one(".requirements")
    req_level, reqs = (None, {})
    if req_el:
        req_level, reqs = _req(norm(req_el.get_text(" ", strip=True)))

    implicit = [norm(m.get_text(" ", strip=True)) for m in pop.select(".implicitMod")]

    return {
        "id": slugify(real),
        "name": real,
        "item_class": item_class,
        "subtype": "",
        "required_level": req_level,
        "requirements": reqs,
        "implicit": implicit,
        "base_stats": base_stats,
        "tags": [item_class] if item_class else [],
        "source": url,
        "patch": "0.5.2",
    }


if __name__ == "__main__":
    import json, sys
    print(json.dumps(parse_detail(sys.argv[1].replace("_", " ")), indent=2, ensure_ascii=False))
