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
    """Mazos con más de 100 cartas: las que menos pierde el mazo al sacarlas (valor + balance de funciones).
    Nunca propone las marcadas «la elegí a propósito»."""
    if deck.total <= 100:
        return None
    excess = deck.total - 100
    have = engine._roles_have.get(deck.id, {})
    rows = []
    for name in deck.cards:
        card = engine.ctx.cards.get(name)
        if name in BASIC_LANDS or not card or card.get("is_land") or name in deck.kept:
            continue
        t = engine.terms(name, deck)
        roles = card_roles(card)
        bal = engine.balance(deck, None, name)
        score = round(t["core"] - bal["value"], 2)
        surplus = [r for r in roles if r in deck.ranges and have.get(r, 0) > deck.ranges[r]["hi"]]
        needed = [r for r in roles if r in deck.ranges and have.get(r, 0) <= deck.ranges[r]["lo"]]
        rows.append({"name": name, "inclusion": t["inclusion"], "synergy": t["synergy"], "fit": t["core"],
                     "neutral": t["neutral"], "score": score, "roles": roles,
                     "strategy_tags": t["strategy_tags"], "commander_tags": t["commander_tags"],
                     "why": engine._why_out(name, t, bal, deck), "balance": engine._bal_text(bal),
                     "surplus": [{"role": r, "have": have.get(r, 0), "avg": deck.ranges[r]["hi"]} for r in surplus],
                     "needed": [{"role": r, "have": have.get(r, 0), "avg": deck.ranges[r]["lo"]} for r in needed]})
    rows.sort(key=lambda r: (r["score"], r["name"]))
    # Si el corte cae dentro de un grupo empatado, no se elige al azar ni por orden alfabético:
    # el grupo completo queda marcado como empate.
    boundary = rows[excess - 1]["score"] if 0 < excess <= len(rows) else None
    after = rows[excess]["score"] if excess < len(rows) else None
    tie_score = boundary if boundary is not None and boundary == after else None
    for i, r in enumerate(rows):
        r["tied"] = tie_score is not None and r["score"] == tie_score
        r["recommended"] = i < excess and not r["tied"]
    tied = [r for r in rows if r["tied"]]
    shown = [r for r in rows if r["recommended"] or r["tied"]] or rows[:excess]
    extra = [r for r in rows if r not in shown][:6]
    no_data = sum(1 for r in rows if r["neutral"])
    return {"total": deck.total, "excess": excess, "candidates": shown + extra,
            "recommended": sum(r["recommended"] for r in rows), "tied": len(tied),
            "tie_slots": excess - sum(r["recommended"] for r in rows), "no_edhrec_data": no_data,
            "kept": sorted(deck.kept & set(deck.cards)),
            "lands": sum(q for n, q in deck.cards.items() if (engine.ctx.cards.get(n) or {}).get("is_land") or n in BASIC_LANDS)}


def picks(engine: Engine, deck: Deck, low: float = 10.0) -> dict:
    """«Tus elecciones propias»: cartas poco jugadas (o sin dato) con este comandante, y si se justifican
    por estrategia, por el comandante o por la función que cubren."""
    have = engine._roles_have.get(deck.id, {})
    out = []
    for name in sorted(deck.cards):
        card = engine.ctx.cards.get(name)
        if name in BASIC_LANDS or not card or card.get("is_land"):
            continue
        t = engine.terms(name, deck)
        if t["edhrec"] and t["inclusion"] >= low:
            continue
        roles = []
        for r in card_roles(card):
            rg = deck.ranges.get(r)
            n = have.get(r, 0)
            status = None if not rg else ("falta" if n < rg["lo"] else "sobra" if n > rg["hi"] else "en rango")
            roles.append({"role": r, "have": n, "lo": rg["lo"] if rg else None, "hi": rg["hi"] if rg else None, "status": status})
        themes = [h for h in t["themes"] if h["inclusion"] >= 10]
        reasons = []
        if themes:
            reasons.append("estrategia")
        elif t["strategy_tags"]:
            reasons.append("estrategia_texto")
        if t["commander_tags"]:
            reasons.append("comandante")
        if any(r["status"] == "falta" for r in roles):
            reasons.append("funcion")
        verdict = ("propia" if name in deck.kept else "justificada" if reasons else "sin_razon")
        out.append({"name": name, "inclusion": t["inclusion"] if t["edhrec"] else None, "synergy": t["synergy"] if t["edhrec"] else None,
                    "themes": themes, "strategy_tags": t["strategy_tags"], "commander_tags": t["commander_tags"],
                    "roles": roles, "reasons": reasons, "verdict": verdict, "kept": name in deck.kept})
    order = {"sin_razon": 0, "justificada": 1, "propia": 2}
    out.sort(key=lambda p: (order[p["verdict"]], p["inclusion"] or 0, p["name"]))
    return {"cards": out, "low": low, "strategy_tags": sorted(deck.strategy_tags),
            "themes": [t["name"] for t in deck.themes]}


def _trim(gc_in: list[str], fast: list[str], gmax: int, fmax: int) -> list[str]:
    """Game Changers a sacar para quedar en el límite (primero el maná rápido sobrante; gc_in va de menos a más jugado)."""
    out = [n for n in gc_in if n in fast][:max(0, len(fast) - fmax)]
    rest = [n for n in gc_in if n not in out]
    return out + rest[:max(0, len(rest) - gmax)]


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
    fast = crit.get("mana_rapido", {}).get("cards", [])

    cands = []
    for name in stats:
        card = engine.ctx.cards.get(name)
        if not card or name in deck.cards or name in deck.commanders or card.get("is_land"):
            continue
        if not card.get("legal_commander", 1) or not set(card.get("color_identity", "")) <= set(deck.identity):
            continue
        cands.append(name)
    cands.sort(key=lambda n: -stats[n]["inclusion"])
    from .gamechangers import FAST_MANA
    gc_c = [n for n in cands if engine.ctx.cards[n].get("game_changer")]
    gc_c3 = [n for n in gc_c if n not in FAST_MANA]
    tutor_c = [n for n in cands if "tutores" in card_roles(engine.ctx.cards[n]) and n not in gc_c]
    extra_c = [n for n in cands if n in members.get("turnos_extra", set())]
    e = lambda names: [_entry(engine, n, deck, owned) for n in names]  # noqa: E731

    return {
        "official": official.get("level"), "plays_as": deck.bracket,
        "current": {"game_changers": len(gc_in), "mana_rapido": len(fast), "combos_2": len(combos), "turnos_extra": len(extra), "destruccion_tierras": len(mld)},
        "targets": {
            "2": {"remove": {"game_changers": gc_in, "combos_2": combos, "destruccion_tierras": mld,
                             "turnos_extra": extra[1:]},
                  "add": {"tutores": e(tutor_c[:8])}, "gc_slots": 0},
            "3": {"remove": {"game_changers": _trim(gc_in, fast, 3, 0), "destruccion_tierras": mld, "combos_2": combos,
                             "turnos_extra": extra[1:]},
                  "add": {"game_changers": e(gc_c3[:8]), "tutores": e(tutor_c[:8]), "turnos_extra": e(extra_c[:1] if not extra else [])},
                  "gc_slots": max(0, 3 - (len(gc_in) - len(fast)))},
            "4": {"remove": {"game_changers": _trim(gc_in, fast, 6, 3), "destruccion_tierras": mld},
                  "add": {"game_changers": e(gc_c[:12]), "tutores": e(tutor_c[:8]), "turnos_extra": e(extra_c[:6])},
                  "gc_slots": max(0, 6 - len(gc_in))},
        },
    }
