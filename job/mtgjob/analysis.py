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


_YOU_DRAW = re.compile(
    r"(?:^|[.:,\n]\s*|\bthen |\band |\bmay )draw (?:a|an|one|two|three|four|five|x|that many|cards|\w+ cards?)\b"
    r"|\byou draw\b|\bdraws? cards equal\b")
_OTHERS_DRAW = re.compile(r"(?:target players?|each player|each opponent|an opponent|that player|two target players)\s+(?:each\s+)?draws?\b")
_SAC_DRAW = re.compile(r"sacrifice (?:this|~|[^:]{0,40}):\s*draw a card", re.I)


def refine_roles(roles: list[str], card: dict) -> list[str]:
    """Corrige la etiqueta «draw» de Scryfall: Robo solo si TÚ robas cartas de verdad.
    - No cuenta que otros roben (Gleaming Splendor: «two target players each draw»).
    - No cuenta el robo de una piedra de maná que se sacrifica para robar (Commander's Sphere): eso es Ramp."""
    if "robo" not in roles:
        return roles
    text = (card.get("oracle_text") or "").lower().replace(card.get("name", "").lower(), "~")
    mine = [m for m in _YOU_DRAW.finditer(text)]
    if not mine:
        return [r for r in roles if r != "robo"]
    # «Two target players each draw a card»: el «draw» pertenece a otros jugadores
    others = [o.span() for o in _OTHERS_DRAW.finditer(text)]
    mine = [m for m in mine if not any(a <= m.start() + 1 <= b for a, b in others)]
    if not mine:
        return [r for r in roles if r != "robo"]
    if "ramp" in roles and _SAC_DRAW.search(text) and len(mine) == 1:
        return [r for r in roles if r != "robo"]
    return roles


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
    """Bracket según las reglas oficiales del 14-12-2026 (ver gamechangers.py)."""
    from .gamechangers import BRACKETS, FAST_MANA, category, is_gc
    names = {n for n, _, _ in cards}
    gc = sorted(n for n, _, c in cards if c and is_gc(n, c.get("game_changer")))
    fast = [n for n in gc if n in FAST_MANA]
    two = [c for c in included_combos if len(c["cards"]) == 2]
    extra = sorted(names & bracket_tags.get("turnos_extra", set()))
    mld = sorted(names & bracket_tags.get("destruccion_tierras", set()))
    tutors = sorted(n for n, _, c in cards if "tutores" in card_roles(c))

    level, reasons = 2, []
    if gc:
        level = 3
        reasons.append(f"{len(gc)} Game Changer{'s' if len(gc) > 1 else ''} (Clash permite hasta 3)")
    if len(gc) > 3:
        level = 4
        reasons.append("más de 3 Game Changers")
    if fast:
        level = max(level, 4)
        reasons.append("maná rápido permanente (Clash no permite ninguno)")
    if two:
        level = max(level, 4)
        reasons.append("combo de 2 cartas (Clash no lo permite en ningún turno)")
    if len(extra) > 1:
        level = max(level, 4)
        reasons.append("más de 1 turno extra (guía: máximo 1 hasta Clash)")
    if len(gc) > 6 or len(fast) > 3:
        level = 5
        reasons.append("sobre los límites de High-Power (6 Game Changers, 3 de maná rápido)")
    if mld:
        level = 5
        reasons.append("destrucción masiva de tierras (solo Unlimited)")
    criteria = [
        {"key": "game_changers", "label": "Game Changers", "count": len(gc), "cards": gc,
         "categories": {n: category(n, card_roles(c)) for n, _, c in cards if n in gc}},
        {"key": "mana_rapido", "label": "Maná rápido permanente", "count": len(fast), "cards": fast},
        {"key": "combos_2", "label": "Combos de 2 cartas", "count": len(two),
         "cards": [" + ".join(c["cards"]) for c in two]},
        {"key": "turnos_extra", "label": "Turnos extra", "count": len(extra), "cards": extra},
        {"key": "destruccion_tierras", "label": "Destrucción masiva de tierras", "count": len(mld), "cards": mld},
        {"key": "tutores", "label": "Tutores (informativo)", "count": len(tutors), "cards": tutors},
    ]
    return {"level": level, "name": BRACKETS[level][0], "reasons": reasons, "criteria": criteria, "rules": "2026-12-14"}
