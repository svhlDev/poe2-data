#!/usr/bin/env python3
"""Curated league / endgame mechanic records for patch 0.5.x.

These are a hand-authored convenience layer (spec section 5.8). Facts are kept
conservative and sourced; mechanics are drawn from GGG's 0.5.0 "Return of the
Ancients" notes and the Runes of Aldur league coverage. Verify live for exact
numbers.
"""

PATCH = "0.5.2"

RECORDS = [
    {
        "id": "runes-of-aldur",
        "name": "Runes of Aldur",
        "type": "league mechanic",
        "summary": "The 0.5.0 league mechanic, centred on Kalguuran runesmithing. "
                   "Ancient Ezomyte Remnants appear in areas; the player inscribes "
                   "symbols and chooses runes/currency, which spawns Rune-empowered "
                   "enemies that must be defeated to claim the reward.",
        "rules": [
            "Each area can contain Ezomyte Remnants offering a choice between runes and currency items.",
            "Inscribing a Remnant lets you pick from a set of crafting rooms / reward options.",
            "A Remnant has between 2 and 7 slots; more slots make the encounter harder but the reward selection richer.",
            "Selecting rewards spawns enemies empowered by the chosen Runes; defeat them to collect.",
        ],
        "rewards": [
            "Over 150 new Runes",
            "Runic Alloys and Runeforging crafting materials",
            "New Unique items, monsters (30+ types), bosses and Pinnacle Bosses",
            "League Challenges award pieces of the Knight of Aldur cosmetic armour set",
        ],
        "interactions": [
            "Feeds the Runeforging crafting system.",
            "Runes obtained socket into the Augment sockets on weapons and armour (see socketables).",
        ],
        "source": "https://pathofexile2.wiki.fextralife.com/Runes+of+Aldur",
        "patch": PATCH,
    },
    {
        "id": "runeforging",
        "name": "Runeforging",
        "type": "endgame system",
        "summary": "A crafting system introduced with Runes of Aldur. Crafting "
                   "materials (Runic Alloys and recipes) found via the league are used "
                   "to enhance Rare and Unique items.",
        "rules": [
            "Use Runic Recipes and Runic Alloys gathered from Remnant encounters.",
            "Applies enhancements to Rares and Uniques rather than to white/blue bases only.",
        ],
        "rewards": [
            "Upgraded Rare and Unique gear",
        ],
        "interactions": [
            "Consumes materials dropped by the Runes of Aldur league mechanic.",
        ],
        "source": "https://maxroll.gg/poe2/news/path-of-exile-2-0-5-0-return-of-the-ancients-guide-updates-more",
        "patch": PATCH,
    },
    {
        "id": "waystones-and-the-atlas",
        "name": "Waystones and the Atlas",
        "type": "endgame system",
        "summary": "Endgame map progression. Waystones open Maps on the Atlas; the "
                   "Atlas passive (endgame) tree shapes which content and rewards appear.",
        "rules": [
            "Run Waystones to open and clear Maps, which can drop higher-tier Waystones.",
            "Allocate Atlas passive points to weight league content, rewards and difficulty.",
        ],
        "rewards": [
            "Higher-tier Waystones, currency, and access to pinnacle content",
        ],
        "interactions": [
            "0.5.2 added an 'On the Wind' multichoice Keystone Atlas passive for Azmeri Spirits.",
            "Atlas weighting affects how often Runes of Aldur and other mechanics appear.",
        ],
        "source": "https://poe2db.tw/us/EndGame",
        "patch": PATCH,
    },
    {
        "id": "pinnacle-bosses",
        "name": "Pinnacle Bosses",
        "type": "endgame system",
        "summary": "The hardest endgame encounters, accessed by collecting keys/fragments "
                   "from mapping and league content.",
        "rules": [
            "Gather the required fragments/keys from endgame activities to open each fight.",
            "Pinnacle fights gate the strongest unique rewards.",
        ],
        "rewards": [
            "Pinnacle-exclusive Unique items and crafting materials",
        ],
        "interactions": [
            "Runes of Aldur adds new Bosses and Pinnacle Bosses to the pool.",
        ],
        "source": "https://poe2db.tw/us/EndGame",
        "patch": PATCH,
    },
]
