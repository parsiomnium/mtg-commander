"""Análisis guardados por mazo: recortes para llegar a 100 y plan para jugar en otro bracket oficial."""
from __future__ import annotations

from .analysis import card_roles
from .decklist import BASIC_LANDS
from .engine import Deck, Engine


def _entry(engine: Engine, name: str, deck: Deck, owned: dict[str, list[str]]) -> dict:
    t = engine.terms(name, deck)
    inv = engine.ctx.inventory.get(name) or {}
    price = engine.ctx.prices.get(name) or {}
    return {"name": name, "inclusion": t["inclusion"], "synergy": t["synergy"], "fit": t["fit"],
            "in_decks": [d for d in owned.get(name, []) if d != deck.name],
            "free": inv.get("free_qty") if inv.get("known") else None, "usd": price.get("usd")}


def cuts(engine: Engine, deck: Deck) -> dict | None:
    """Mazos con más de 100 cartas: las de menor encaje, priorizando funciones sobre el promedio."""
    if deck.total <= 100:
        return None
    excess = deck.total - 100
    avgs = engine.ctx.edhrec_meta.get(deck.slug or "", {}).get("role_avgs", {})
    have = engine._roles_have.get(deck.id, {})
    rows = []
    for name in deck.cards:
        card = engine.ctx.cards.get(name)
        if name in BASIC_LANDS or not card or card.get("is_land"):
            continue
        t = engine.terms(name, deck)
        roles = card_roles(card)
        surplus = [r for r in roles if avgs.get(r) is not None and have.get(r, 0) > avgs[r]]
        needed = [r for r in roles if avgs.get(r) and have.get(r, 0) <= avgs[r]]
        # Sacar una carta de una función que ya está sobre el promedio cuesta menos.
        score = t["fit"] - (5 if surplus else 0) + (5 if needed else 0)
        rows.append({"name": name, "inclusion": t["inclusion"], "synergy": t["synergy"], "fit": t["fit"],
                     "score": round(score, 2), "roles": roles,
                     "surplus": [{"role": r, "have": have.get(r, 0), "avg": avgs[r]} for r in surplus],
                     "needed": [{"role": r, "have": have.get(r, 0), "avg": avgs[r]} for r in needed]})
    rows.sort(key=lambda r: (r["score"], r["name"]))
    # Si el corte cae dentro de un grupo empatado (típico: cartas sin datos en EDHREC), no se elige
    # al azar ni por orden alfabético: el grupo completo queda marcado como empate.
    boundary = rows[excess - 1]["score"] if 0 < excess <= len(rows) else None
    after = rows[excess]["score"] if excess < len(rows) else None
    tie_score = boundary if boundary is not None and boundary == after else None
    for i, r in enumerate(rows):
        r["tied"] = tie_score is not None and r["score"] == tie_score
        r["recommended"] = i < excess and not r["tied"]
    tied = [r for r in rows if r["tied"]]
    shown = [r for r in rows if r["recommended"] or r["tied"]] or rows[:excess]
    extra = [r for r in rows if r not in shown][:6]
    no_data = sum(1 for r in rows if r["inclusion"] == 0)
    return {"total": deck.total, "excess": excess, "candidates": shown + extra,
            "recommended": sum(r["recommended"] for r in rows), "tied": len(tied),
            "tie_slots": excess - sum(r["recommended"] for r in rows), "no_edhrec_data": no_data,
            "lands": sum(q for n, q in deck.cards.items() if (engine.ctx.cards.get(n) or {}).get("is_land") or n in BASIC_LANDS)}


def bracket_plan(engine: Engine, deck: Deck, official: dict, members: dict[str, set[str]],
                 owned: dict[str, list[str]]) -> dict:
    """Qué sacar o agregar para jugar el mazo en bracket 2, 3 o 4 según los criterios oficiales."""
    crit = {c["key"]: c for c in official.get("criteria", [])}
    stats = engine.ctx.edhrec.get(deck.slug or "", {})
    gc_in = sorted(crit.get("game_changers", {}).get("cards", []),
                   key=lambda n: (stats.get(n) or {}).get("inclusion", 0))
    combos = crit.get("combos_2", {}).get("cards", [])
    mld = crit.get("destruccion_tierras", {}).get("cards", [])
    extra = crit.get("turnos_extra", {}).get("cards", [])

    cands = []
    for name in stats:
        card = engine.ctx.cards.get(name)
        if not card or name in deck.cards or name in deck.commanders or card.get("is_land"):
            continue
        if not card.get("legal_commander", 1) or not set(card.get("color_identity", "")) <= set(deck.identity):
            continue
        cands.append(name)
    cands.sort(key=lambda n: -stats[n]["inclusion"])
    gc_c = [n for n in cands if engine.ctx.cards[n].get("game_changer")]
    tutor_c = [n for n in cands if "tutores" in card_roles(engine.ctx.cards[n]) and n not in gc_c]
    extra_c = [n for n in cands if n in members.get("turnos_extra", set())]
    e = lambda names: [_entry(engine, n, deck, owned) for n in names]  # noqa: E731

    return {
        "official": official.get("level"), "plays_as": deck.bracket,
        "current": {"game_changers": len(gc_in), "combos_2": len(combos), "turnos_extra": len(extra), "destruccion_tierras": len(mld)},
        "targets": {
            "2": {"remove": {"game_changers": gc_in, "combos_2": combos, "destruccion_tierras": mld,
                             "turnos_extra": extra if len(extra) >= 2 else []},
                  "add": {"tutores": e(tutor_c[:8])}, "gc_slots": 0},
            "3": {"remove": {"game_changers": gc_in[:max(0, len(gc_in) - 3)], "destruccion_tierras": mld, "combos_2": combos},
                  "add": {"game_changers": e(gc_c[:8]), "tutores": e(tutor_c[:8]), "turnos_extra": e(extra_c[:6])},
                  "gc_slots": max(0, 3 - len(gc_in))},
            "4": {"remove": {},
                  "add": {"game_changers": e(gc_c[:12]), "tutores": e(tutor_c[:8]), "turnos_extra": e(extra_c[:6])},
                  "gc_slots": None},
        },
    }
