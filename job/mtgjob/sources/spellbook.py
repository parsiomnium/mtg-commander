"""Commander Spellbook: combos presentes en un mazo y combos a una carta de distancia.

API pública: https://backend.commanderspellbook.com/schema/swagger/
"""
from __future__ import annotations

from ..http import request_json

URL = "https://backend.commanderspellbook.com/find-my-combos"


def _combo(v: dict) -> dict:
    cards = [u.get("card", {}).get("name") for u in v.get("uses", []) if u.get("card")]
    produces = [p.get("feature", {}).get("name") for p in v.get("produces", []) if p.get("feature")]
    return {"id": str(v.get("id")), "cards": [c for c in cards if c], "produces": ", ".join(p for p in produces if p)}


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
