#!/usr/bin/env python3
"""Parse poe2db unique-item list + detail pages into schema records."""

import re

from bs4 import BeautifulSoup

from fetch import get
from gems import slugify, norm

LIST_URL = "https://poe2db.tw/us/Unique_item"


def parse_list():
    """Return [{name_hint, url}] for every unique (dedup by URL)."""
    s = BeautifulSoup(get(LIST_URL), "html.parser")
    out = {}
    for a in s.select("a.UniqueItem[href^='/us/']"):
        href = a.get("href")
        out.setdefault("https://poe2db.tw" + href, norm(a.get_text(" ", strip=True)))
    return [{"url": u, "name_hint": n} for u, n in out.items()]


def parse_detail(url, html=None):
    if html is None:
        html = get(url)
    s = BeautifulSoup(html, "html.parser")
    pop = s.select_one(".newItemPopup.UniquePopup") or s.select_one(".newItemPopup")
    if pop is None:
        return None

    names = pop.select(".itemName")
    name = norm(names[0].get_text(" ", strip=True)) if names else None
    base = norm(names[1].get_text(" ", strip=True)) if len(names) > 1 else ""

    props = [norm(d.get_text(" ", strip=True)) for d in pop.select(".property")]
    item_class = props[0] if props else ""

    req_el = pop.select_one(".requirements")
    req_level = None
    if req_el:
        m = re.search(r"Level\s+(\d+)", req_el.get_text(" ", strip=True))
        if m:
            req_level = int(m.group(1))

    implicit = [norm(m.get_text(" ", strip=True)) for m in pop.select(".implicitMod")]
    explicit = [norm(m.get_text(" ", strip=True)) for m in pop.select(".explicitMod")]
    flavour = " ".join(norm(m.get_text(" ", strip=True)) for m in pop.select(".flavourText"))

    rec = {
        "id": slugify(name),
        "name": name,
        "base": slugify(base) if base else "",
        "base_name": base,
        "item_class": item_class,
        "required_level": req_level,
        "implicit": implicit,
        "explicit": explicit,
        "notable_interactions": "",
        "flavour": flavour,
        "source": url,
        "patch": "0.5.2",
    }
    return rec


if __name__ == "__main__":
    import json, sys
    print(json.dumps(parse_detail("https://poe2db.tw/us/" + sys.argv[1]), indent=2, ensure_ascii=False))
