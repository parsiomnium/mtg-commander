"""Perfil de estrategia del mazo (igual que web/server/utils/profile.ts).

Motor de maná: cuenta como `ramp_equiv` cartas de ramp. Motor de robo: baja el mínimo de Robo en `robo_less`.
Sin perfil guardado se usa lo detectado del texto del comandante.
"""
from __future__ import annotations

import json
import re

MANA_RX = re.compile(r"create[^.]*\b(lotus|treasure|gold|powerstone)\b[^.]*token|whenever[^.]*,\s*add\s", re.I)
DRAW_RX = re.compile(r"whenever[^.]*\bdraw (?:a|one|two|three) cards?|at the beginning of[^.]*\bdraw (?:a|one|two) cards?", re.I)


def detect(commander_texts: list[str | None]) -> dict:
    text = "\n".join(t for t in commander_texts if t)
    once = bool(re.search(r"once (each|per) turn", text, re.I))
    return {"mana": {"on": bool(MANA_RX.search(text)), "ramp_equiv": 4 if once else 6, "lands_less": 3 if once else 4},
            "draw": {"on": bool(DRAW_RX.search(text)), "robo_less": 2},
            "few_lands": False, "roles": {}}


def read(stored: str | None, commander_texts: list[str | None]) -> dict:
    det = detect(commander_texts)
    try:
        saved = json.loads(stored) if stored else None
    except ValueError:
        saved = None
    if not saved:
        return det
    return {"mana": {**det["mana"], **(saved.get("mana") or {})}, "draw": {**det["draw"], **(saved.get("draw") or {})},
            "few_lands": bool(saved.get("few_lands")), "roles": saved.get("roles") or {}}


def apply_roles(ranges: dict, prof: dict) -> dict:
    """Elección propia por función: «no lo juego» = mínimo 0; mínimo propio = ese mínimo (igual que la web)."""
    for k, c in (prof.get("roles") or {}).items():
        r = ranges.get(k) or {"lo": 0, "hi": 0, "typ": 0}
        if c.get("mode") == "none":
            ranges[k] = {**r, "lo": 0}
        elif c.get("mode") == "min":
            n = int(c.get("n") or 0)
            ranges[k] = {**r, "lo": n, "hi": max(r.get("hi", 0), n)}
    return ranges
