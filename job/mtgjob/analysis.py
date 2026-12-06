"""Cálculos por mazo: funciones, curva, colores y bracket.

La curva y los colores también se calculan en la web (web/server/utils/analysis.ts)
para mostrarlos al instante; aquí se usan para el motor y el bracket.
"""
from __future__ import annotations

import re

from .config import ROLE_TAGS

_PIP = re.compile(r"\{([^}]+)\}")


def card_roles(card: dict | None) -> list[str]:
    if not card:
        return []
    import json
    raw = card.get("roles_override") or card.get("roles") or "[]"
    roles = json.loads(raw) if isinstance(raw, str) else list(raw)
    return [r for r in roles if r in ROLE_TAGS]


def role_counts(cards: list[tuple[str, int, dict | None]]) -> dict[str, int]:
    counts = {r: 0 for r in ROLE_TAGS}
    for _, qty, card in cards:
        for r in card_roles(card):
            counts[r] += qty
    return counts


def pips(mana_cost: str) -> dict[str, float]:
    out: dict[str, float] = {}
    for sym in _PIP.findall(mana_cost or ""):
        parts = [p for p in sym.split("/") if p in "WUBRG"]
        for p in parts:  # híbrido: medio símbolo para cada color
            out[p] = out.get(p, 0) + 1 / len(parts)
    return out


def curve(cards: list[tuple[str, int, dict | None]]) -> dict:
    buckets = [0] * 8
    total = n = 0
    for _, qty, card in cards:
        if not card or card.get("is_land"):
            continue
        cmc = int(card.get("cmc") or 0)
        buckets[min(cmc, 7)] += qty
        total += cmc * qty
        n += qty
    return {"buckets": buckets, "spells": n, "avg": round(total / n, 2) if n else 0}


def bracket(cards: list[tuple[str, int, dict | None]], included_combos: list[dict],
            bracket_tags: dict[str, set[str]]) -> dict:
    names = {n for n, _, _ in cards}
    gc = sorted(n for n, _, c in cards if c and c.get("game_changer"))
    two = [c for c in included_combos if len(c["cards"]) == 2]
    extra = sorted(names & bracket_tags.get("turnos_extra", set()))
    mld = sorted(names & bracket_tags.get("destruccion_tierras", set()))
    tutors = sorted(n for n, _, c in cards if "tutores" in card_roles(c))

    level, reasons = 2, []
    if mld:
        level, reasons = 4, reasons + ["destrucción masiva de tierras"]
    if len(gc) > 3:
        level = max(level, 4)
        reasons.append("más de 3 Game Changers")
    elif gc:
        level = max(level, 3)
        reasons.append("Game Changers (bracket 3 permite hasta 3)")
    if two:
        level = max(level, 3)
        reasons.append("combo de 2 cartas (bracket 3 solo lo permite tarde en la partida)")
    if len(extra) >= 2:
        level = max(level, 3)
        reasons.append("varios turnos extra: revisar si se encadenan")
    criteria = [
        {"key": "game_changers", "label": "Game Changers", "count": len(gc), "cards": gc},
        {"key": "combos_2", "label": "Combos de 2 cartas", "count": len(two),
         "cards": [" + ".join(c["cards"]) for c in two]},
        {"key": "turnos_extra", "label": "Turnos extra", "count": len(extra), "cards": extra},
        {"key": "destruccion_tierras", "label": "Destrucción masiva de tierras", "count": len(mld), "cards": mld},
        {"key": "tutores", "label": "Tutores (informativo)", "count": len(tutors), "cards": tutors},
    ]
    return {"level": level, "reasons": reasons, "criteria": criteria}
