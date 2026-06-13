#!/usr/bin/env python3
"""Parse poe2db gem index + gem detail pages into schema records."""

import re
import unicodedata

from bs4 import BeautifulSoup

from fetch import get

GEM_INDEX_URL = "https://poe2db.tw/us/Gem"


def slugify(name):
    s = name.lower()
    s = re.sub(r"['’‘`\"]", "", s)
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def detail_url(name):
    """poe2db detail page = display name, spaces -> underscores."""
    return "https://poe2db.tw/us/" + name.replace(" ", "_")


def norm(text):
    """Normalize dashes and whitespace for clean, ASCII-friendly data."""
    if text is None:
        return text
    text = text.replace("–", "-").replace("—", "-").replace("−", "-")
    text = text.replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def _nums(text):
    """All numbers in a string as floats (handles ranges like (1-20))."""
    return [float(x) for x in re.findall(r"-?\d+\.?\d*", text)]


def parse_index():
    """Return list of {name, url, internal, type, level, tags} for every gem.

    type is 'support' when the internal GemEffects id contains 'Support',
    otherwise 'skill'. Deduplicated by detail URL.
    """
    html = get(GEM_INDEX_URL)
    s = BeautifulSoup(html, "html.parser")
    rows = {}
    for a in s.select('td a[href^="/us/"]'):
        name = a.get_text(strip=True)
        if not name:
            continue
        href = a.get("href")
        url = "https://poe2db.tw" + href
        dh = a.get("data-hover", "")
        m = re.search(r"GemEffects(?:%2F|/)([A-Za-z0-9]+)", dh)
        if not m:
            continue
        internal = m.group(1)
        gtype = "support" if internal.endswith("Support") or "Support" in internal else "skill"
        td = a.find_parent("td")
        full = norm(td.get_text(" ", strip=True)) if td else name
        lvl, tags = None, []
        mm = re.search(r"\((\d+)\)\s*(.*)$", full)
        if mm:
            lvl = int(mm.group(1))
            tags = [t.strip() for t in mm.group(2).split(",") if t.strip()]
        rows.setdefault(url, {
            "name": name, "url": url, "internal": internal,
            "type": gtype, "level": lvl, "tags": tags,
        })
    return list(rows.values())


def _attr_from_requires(text):
    attrs = []
    for a, key in (("Str", "str"), ("Dex", "dex"), ("Int", "int")):
        if re.search(r"\b" + a + r"\b", text):
            attrs.append(key)
    if not attrs:
        return "none"
    return attrs[0] if len(attrs) == 1 else "/".join(attrs)


def parse_detail(name, html=None):
    """Parse a gem detail page into a schema record (skill or support)."""
    url = detail_url(name)
    if html is None:
        html = get(url)
    s = BeautifulSoup(html, "html.parser")
    pop = s.select_one(".newItemPopup.GemPopup") or s.select_one(".newItemPopup")
    if pop is None:
        return None

    nm_el = pop.select_one(".itemName .lc") or pop.select_one(".itemName")
    real_name = nm_el.get_text(strip=True) if nm_el else name

    # tags: all GemTags anchors in the header + first stats property
    tags = []
    for a in pop.select(".itemHeader a.GemTags, .Stats .property:first-child a.GemTags"):
        t = a.get_text(strip=True)
        if t and t not in tags:
            tags.append(t)
    # fallback: header typeLine + first property text
    if not tags:
        head = pop.select_one(".itemName.typeLine")
        if head:
            tags = [t.strip() for t in head.get_text(",", strip=True).split(",") if t.strip()]

    props = {}
    for d in pop.select(".content .property, .Stats .property"):
        txt = norm(d.get_text(" ", strip=True))
        m = re.match(r"([A-Za-z /]+):\s*(.*)$", txt)
        if m:
            props[m.group(1).strip()] = m.group(2).strip()
    req_el = pop.select_one(".requirements")
    if req_el:
        rtxt = norm(req_el.get_text(" ", strip=True))
        mr = re.match(r"Requires:\s*(.*)$", rtxt)
        props["Requires"] = mr.group(1).strip() if mr else rtxt

    is_support = "support" in real_name.lower() or "Support" in tags or \
        any("support" in t.lower() for t in tags)
    # supports on poe2db are typed by their page; detect via cost-multiplier text
    body_text = pop.get_text(" ", strip=True)
    if re.search(r"Supports? .*Skill", body_text) and "Cost" not in props:
        is_support = True

    stats = [norm(m.get_text(" ", strip=True)) for m in pop.select(".explicitMod")]
    quality = [norm(m.get_text(" ", strip=True)) for m in pop.select(".secondaryQualityMod")]
    desc_el = pop.select_one(".secDescrText")
    description = norm(desc_el.get_text(" ", strip=True)) if desc_el else ""

    req = props.get("Requires", "")
    req_level = None
    mlev = re.search(r"Level\s*\(?(\d+)", req)
    if mlev:
        req_level = int(mlev.group(1))
    attribute = _attr_from_requires(req)

    rec = {
        "id": slugify(real_name),
        "name": real_name,
        "tags": tags,
        "attribute": attribute,
        "required_level": req_level,
        "source": url,
        "patch": "0.5.2",
    }

    if is_support:
        rec["type"] = "support"
        if "Cost" in props or "Cost Multiplier" in props:
            rec["cost_multiplier_or_spirit"] = props.get("Cost Multiplier") or props.get("Cost", "")
        rec["stat_modifiers"] = stats
        rec["description"] = description
        if quality:
            rec["quality_bonus"] = quality
    else:
        rec["type"] = "skill"
        cost_txt = props.get("Cost", "")
        if cost_txt:
            cnums = _nums(cost_txt)
            resource = "spirit" if "Spirit" in cost_txt else (
                "life" if "Life" in cost_txt else "mana")
            cost = {"resource": resource}
            if cnums:
                cost["amount"] = cnums[0]
                if len(cnums) > 1:
                    cost["amount_max"] = cnums[-1]
            cost["text"] = norm(cost_txt)
            rec["cost"] = cost
        ct = props.get("Cast Time") or props.get("Attack Time")
        if ct:
            n = _nums(ct)
            rec["cast_time"] = n[0] if n else None
        crit = props.get("Critical Hit Chance") or props.get("Critical Strike Chance")
        if crit:
            n = _nums(crit)
            if n:
                rec["critical_chance"] = n[0]
        # extra properties poe2db exposes (projectile speed, tier, etc.)
        extra = {}
        for k in ("Tier", "Projectile Speed", "Radius", "Attack Speed", "Reservation"):
            if k in props:
                extra[k] = props[k]
        rec["base_stats"] = extra
        rec["stats"] = stats
        rec["quality_bonus"] = quality
        rec["description"] = description

    return rec


if __name__ == "__main__":
    import json, sys
    print(json.dumps(parse_detail(sys.argv[1]), indent=2, ensure_ascii=False))
