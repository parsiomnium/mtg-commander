"""Fuentes falsas para probar el job completo sin red."""
from __future__ import annotations


def card(name, ci, cmc, type_line, mana_cost="", produced="", gc=False):
    return {"oracle_id": "oid-" + name.lower().replace(" ", "-").replace(",", ""), "name": name,
            "mana_cost": mana_cost, "cmc": cmc, "type_line": type_line, "color_identity": ci,
            "produced_mana": produced, "is_land": 1 if "Land" in type_line else 0, "game_changer": 1 if gc else 0,
            "legal_commander": 1, "image_url": None, "scryfall_uri": None, "usd": 1.0, "aliases": [],
            "oracle_text": f"Texto de {name}."}


CARDS = {c["name"]: c for c in [
    card("Kwia Vigorbloom", "GW", 4, "Legendary Creature — Elf Druid", "{2}{G}{W}"),
    card("Lathril, Blade of the Elves", "BG", 4, "Legendary Creature — Elf Noble", "{2}{B}{G}"),
    card("Cultivate", "G", 3, "Sorcery", "{2}{G}"),
    card("Rampant Growth", "G", 2, "Sorcery", "{1}{G}"),
    card("Llanowar Elves", "G", 1, "Creature — Elf Druid", "{G}", "G"),
    card("Horn of Greed", "", 3, "Artifact", "{3}"),
    card("Beast Within", "G", 3, "Instant", "{2}{G}"),
    card("Crashing Drawbridge", "", 2, "Artifact Creature — Wall", "{2}"),
    card("Swords to Plowshares", "W", 1, "Instant", "{W}"),
    card("Demonic Tutor", "B", 2, "Sorcery", "{1}{B}", gc=True),
    card("Command Tower", "", 0, "Land", "", "WUBRG"),
]}

TAGS = {
    "ramp": {"Cultivate", "Rampant Growth", "Llanowar Elves"},
    "draw": {"Horn of Greed"},
    "removal": {"Beast Within", "Swords to Plowshares"},
    "tutor": {"Demonic Tutor"},
}

EDHREC = {
    "kwia-vigorbloom": {"num_decks": 312, "cards": [
        {"name": "Cultivate", "inclusion": 41, "synergy": 6, "num_decks": 128, "potential_decks": 312},
        {"name": "Rampant Growth", "inclusion": 30, "synergy": 2, "num_decks": 94, "potential_decks": 312},
        {"name": "Llanowar Elves", "inclusion": 25, "synergy": 1, "num_decks": 78, "potential_decks": 312},
        {"name": "Horn of Greed", "inclusion": 8, "synergy": 5, "num_decks": 25, "potential_decks": 312},
        {"name": "Beast Within", "inclusion": 38, "synergy": 3, "num_decks": 118, "potential_decks": 312},
        {"name": "Crashing Drawbridge", "inclusion": 20, "synergy": 4, "num_decks": 62, "potential_decks": 312},
        {"name": "Swords to Plowshares", "inclusion": 60, "synergy": 1, "num_decks": 187, "potential_decks": 312},
    ]},
    "lathril-blade-of-the-elves": {"num_decks": 15210, "cards": [
        {"name": "Cultivate", "inclusion": 22, "synergy": -4, "num_decks": 3346, "potential_decks": 15210},
        {"name": "Beast Within", "inclusion": 35, "synergy": 2, "num_decks": 5323, "potential_decks": 15210},
        {"name": "Llanowar Elves", "inclusion": 70, "synergy": 20, "num_decks": 10647, "potential_decks": 15210},
        {"name": "Demonic Tutor", "inclusion": 30, "synergy": 1, "num_decks": 4563, "potential_decks": 15210},
    ]},
}

AVERAGE = {
    "kwia-vigorbloom": {"Cultivate": 1, "Rampant Growth": 1, "Llanowar Elves": 1, "Swords to Plowshares": 1,
                        "Beast Within": 1, "Plains": 40},
    "lathril-blade-of-the-elves": {"Llanowar Elves": 1, "Cultivate": 1, "Forest": 40},
}


class FakeSources:
    def __init__(self):
        self.calls = []

    def fetch_cards(self, names):
        self.calls.append(("cards", tuple(names)))
        return [CARDS[n] for n in names if n in CARDS], [n for n in names if n not in CARDS]

    def tag_members(self, tag):
        return TAGS.get(tag, set())

    def name_from_printed(self, printed, lang="es"):
        return {"Crítica fulminante": "Terminal Criticism"}.get(printed)

    def commander_basics(self, commander):
        return {"set": "fra", "lands": {"Forest": {"image": "https://cards.scryfall.io/normal/front/a/b/ab.jpg", "set": "fra", "set_name": "X"}}}

    def search_names(self, query):
        return {"Demonic Tutor"} if query == "is:gamechanger" else set()

    def edhrec_commander(self, slug):
        page = EDHREC.get(slug)
        if page and slug == "kwia-vigorbloom":
            page = {**page, "themes": [{"theme": "lifegain", "name": "Lifegain", "num_decks": 120},
                                       {"theme": "tokens", "name": "Tokens", "num_decks": 3}]}
        return page

    def edhrec_theme(self, slug, theme):
        self.calls.append(("theme", slug, theme))
        if (slug, theme) == ("kwia-vigorbloom", "lifegain"):
            return {"num_decks": 120, "cards": [
                {"name": "Crashing Drawbridge", "inclusion": 70, "synergy": 30, "num_decks": 84, "potential_decks": 120},
                {"name": "Horn of Greed", "inclusion": 50, "synergy": 20, "num_decks": 60, "potential_decks": 120},
                {"name": "Cultivate", "inclusion": 45, "synergy": 2, "num_decks": 54, "potential_decks": 120},
                {"name": "Rampant Growth", "inclusion": 5, "synergy": 0, "num_decks": 6, "potential_decks": 120, "is_new": True},
            ]}
        return None

    def edhrec_average(self, slug, theme=None):
        if theme:
            return {"Crashing Drawbridge": 1, "Horn of Greed": 1, "Cultivate": 1, "Plains": 40} if theme == "lifegain" else {}
        return AVERAGE.get(slug, {})

    def edhrec_salt(self):
        return {"Demonic Tutor": 1.9, "Cultivate": 0.6}

    def ck_prices(self):
        return {"Cultivate": 0.79, "Beast Within": 1.49}

    def fx(self):
        return ("2026-12-05", 940.5)

    def combos(self, commanders, main):
        return {"included": [], "almost": []}


KWIA = """1 Rampant Growth
1 Llanowar Elves
1 Horn of Greed
1 Crashing Drawbridge
1 Swords to Plowshares
1 Command Tower
47 Forest
47 Plains

1 Kwia Vigorbloom
"""

LATHRIL = """1 Cultivate
1 Beast Within
1 Llanowar Elves
1 Demonic Tutor
95 Forest

1 Lathril, Blade of the Elves
"""
