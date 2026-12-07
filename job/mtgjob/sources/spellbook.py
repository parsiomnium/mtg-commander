"""Commander Spellbook: combos presentes en un mazo y combos a una carta de distancia.

API pública: https://backend.commanderspellbook.com/schema/swagger/
"""
from __future__ import annotations

from ..http import request_json

URL = "https://backend.commanderspellbook.com/find-my-combos"


def _combo(v: dict) -> dict:
    uses = [u for u in v.get("uses", []) or [] if (u.get("card") or {}).get("name")]
    cards = [u["card"]["name"] for u in uses]
    produces = [p.get("feature", {}).get("name") for p in v.get("produces", []) if p.get("feature")]
    prereq = "\n".join(x.strip() for x in (v.get("easyPrerequisites") or "", v.get("notablePrerequisites") or "") if x and x.strip())
    requires = [(r.get("template") or {}).get("name") for r in v.get("requires", []) or []]
    return {
        "id": str(v.get("id")), "cards": cards, "produces": ", ".join(p for p in produces if p),
        "description": (v.get("description") or "").strip(),
        "prereq": prereq,
        "mana_needed": (v.get("manaNeeded") or "").strip(),
        # Dónde tiene que estar cada carta: B campo, H mano, G cementerio, L biblioteca, E exilio, C zona de mando
        "uses": [{"name": u["card"]["name"], "zones": u.get("zoneLocations") or []} for u in uses],
        "requires": [r for r in requires if r],
        "popularity": v.get("popularity"),
    }


def parse(res: dict, deck_cards: set[str]) -> dict:
    results = res.get("results", res) if isinstance(res, dict) else {}
    included = [_combo(v) for v in results.get("included", []) or []]
    almost = []
    for key in ("almost_included", "almostIncluded"):
        for v in results.get(key, []) or []:
            c = _combo(v)
            c["missing"] = [n for n in c["cards"] if n not in deck_cards]
            if len(c["missing"]) == 1:
                almost.append(c)
    return {"included": included, "almost": almost}


def find_combos(commanders: list[str], main: list[str]) -> dict:
    body = {"commanders": [{"card": c, "quantity": 1} for c in commanders],
            "main": [{"card": c, "quantity": 1} for c in main]}
    res = request_json(URL, method="POST", body=body, min_interval=1.0) or {}
    return parse(res, set(commanders) | set(main))
