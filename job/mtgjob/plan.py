"""Plan del mazo: cómo gana, qué pide el comandante, qué recursos gasta y cuáles cuida.

Lo guarda la usuaria en `decks.plan` (JSON). Sin plan guardado, el motor sigue como antes (EDHREC + texto).
Con plan:
  - Una carta suma si empuja el reloj del mazo o sus mecánicas clave; si solo empuja otro reloj, queda
    «filtrada por el plan» (se muestra aparte, con su motivo).
  - «Activa al comandante» = cumple exactamente lo que pide (sin familias: fichas ≠ atacar).
  - Recursos: gastar lo que el mazo gasta suma; gastar lo que cuida resta. Así sacrificar es bueno en un mazo
    de sacrificio y malo en uno que cuida sus criaturas.
  - Piezas del plan (cartas del reloj, de las mecánicas clave y las protegidas) no se proponen para salir.
"""
from __future__ import annotations

import json
import re

# Relojes: cómo gana el mazo. Patrón sobre el texto (sin recordatorios).
WINS: dict[str, tuple[str, str]] = {
    "veneno": ("Veneno", r"\binfect\b|\btoxic\b|poison counters?|\bproliferate\b"),
    # Solo lo que de verdad empuja el combate: potenciar, evasión para el equipo, doble golpe, combates extra
    "combate": ("Daño de combate", r"creatures you control (?:get \+|have |gain )|double strike|additional combat|extra combat|"
                                    r"whenever (?:a|one or more) creatures? you control attack|"
                                    r"(?:target|each) creature you control gets \+\d|can't be blocked|double the power"),
    "drenar": ("Drenar vidas", r"(?:each|target) opponent loses \d+ life|each opponent loses|loses life equal|"
                               r"deals? \d+ damage to each opponent"),
    "combo": ("Combo", r"untap (?:target|all|each)|\bcopy\b|infinite|search your library for a card"),
    "remates": ("Remates grandes", r"extra turn|\bannihilator\b|you win the game"),
    "moler": ("Moler", r"\bmills?\b|puts? the top \w+ cards? of (?:his|her|their) library into"),
}
# Mecánicas clave (catálogo `mechanics.json`) -> patrón de texto de la carta
MECH_RX: dict[str, str] = {
    "infectar": r"\binfect\b",
    "proliferar": r"\bproliferate\b",
    "veneno": r"poison counters?|\btoxic\b",
    "contadores": r"\+1/\+1 counters?",
    "fichas": r"\bcreate[^.]*\btokens?\b",
    "ganar_vida": r"\byou gain\b|\blifelink\b|whenever you gain life",
    "sacrificio": r"sacrifice another|sacrifice a creature|whenever another creature you control dies",
    "reanimar": r"from your graveyard to the battlefield",
    "artefactos": r"artifact spell|whenever an artifact|artifacts you control|for each artifact",
    "ataque": r"whenever (?:a|one or more) creatures? you control attacks?|creatures you control have haste",
    "robo": r"\bdraws? (?:a|two|three|x) cards?",
    "tierras": r"\blandfall\b|whenever a land you control enters|play an additional land",
}
# Qué pide el comandante -> etiquetas de `tags.py` que lo cumplen exactamente
WANTS: dict[str, tuple[str, set[str]]] = {
    "ataque": ("Criaturas que ataquen", {"attack"}),
    "fichas": ("Fichas", {"tokens"}),
    "vida": ("Ganar vida", {"lifegain"}),
    "contadores": ("Contadores", {"counters", "proliferate", "infect"}),
    "sacrificio": ("Sacrificar", {"sacrifice"}),
    "entra": ("Criaturas que entran", {"etb_creature"}),
}
# Recursos: patrón de «la carta gasta/usa esto»
RESOURCES: dict[str, tuple[str, str]] = {
    "contadores_m1": ("Contadores −1/−1", r"-1/-1 counters?"),
    "vida": ("Vidas propias", r"\byou lose \d+ life|\bpay \d+ life|\blose (?:\d+|x) life|deals \d+ damage to you"),
    "criaturas": ("Criaturas propias", r"sacrifice (?:a|another|an?|two|x) (?:creature|nontoken creature)"),
    "mano": ("Mano propia", r"(?<!player )(?<!opponent )\bdiscard (?:a|two|x|your hand|that many)"),
    "cementerio": ("Cementerio propio", r"exile [^.]*from your graveyard"),
}
# Recurso que el mazo gasta -> desventajas de `direct.py` que dejan de serlo
RESOURCE_DRAWBACKS = {"vida": {"pierde vida", "te hace daño"}, "mano": {"descarta"}, "criaturas": {"se sacrifica"}}
# Reloj -> etiquetas de estrategia (para el término «estrategia» cuando hay plan)
WIN_TAGS = {"veneno": {"infect", "proliferate"}, "combate": {"attack", "anthem", "go_wide_payoff"},
            "drenar": set(), "combo": set(), "remates": {"big"}, "moler": set()}
MECH_TAGS = {"infectar": {"infect"}, "proliferar": {"proliferate"}, "veneno": {"infect"}, "contadores": {"counters"},
             "fichas": {"tokens"}, "ganar_vida": {"lifegain", "lifegain_payoff"}, "sacrificio": {"sacrifice"},
             "ataque": {"attack"}}

# Funciones por texto (por si a la carta le faltan las etiquetas de Scryfall)
_RX_FUNC = re.compile(r"\bdraws? (?:a|an|one|two|three|x|that many) cards?|destroy target|exile target|\badd \{|"
                      r"search your library|counter target|return target [^.]* to (?:its|their) owner's hand|"
                      r"hexproof|indestructible", re.I)

_TOKENS_NO_INFECT = re.compile(r"\bcreate[^.]*creature tokens?", re.I)

RESOURCE_W = 12.0      # por recurso que encaja (o choca) con el plan
PLAN_W = 25.0          # empuja el reloj o una mecánica clave

_RX_WIN = {k: re.compile(p, re.I) for k, (_, p) in WINS.items()}
_RX_MECH = {k: re.compile(p, re.I) for k, p in MECH_RX.items()}
_RX_RES = {k: re.compile(p, re.I) for k, (_, p) in RESOURCES.items()}


def read(raw) -> dict | None:
    """Plan guardado (JSON) normalizado, o None si no hay."""
    if not raw:
        return None
    try:
        p = json.loads(raw) if isinstance(raw, str) else dict(raw)
    except (TypeError, ValueError):
        return None
    out = {k: [x for x in (p.get(k) or []) if isinstance(x, str)] for k in ("wins", "wants", "spends", "protects", "protected")}
    return out if out["wins"] or out["wants"] or out["spends"] or out["protects"] else None


def _text(card: dict | None) -> str:
    return re.sub(r"\([^)]*\)", "", (card or {}).get("oracle_text") or "")


def _is_big(card: dict) -> bool:
    try:
        return "Creature" in (card.get("type_line") or "") and float(card.get("power") or 0) >= 6
    except (TypeError, ValueError):
        return False


def wins_of(card: dict | None) -> set[str]:
    t = _text(card)
    out = {k for k, rx in _RX_WIN.items() if rx.search(t)}
    if card and _is_big(card):
        out.add("remates")
    return out


def combat_ok(card: dict | None) -> bool:
    """Sirve para pegar aunque no empuje el plan: criatura que pega (fuerza 3+, vuela o crece con X) o crea criaturas.
    No suma puntos; solo evita que quede «filtrada» en un mazo de combate."""
    if not card:
        return False
    t = _text(card)
    if _TOKENS_NO_INFECT.search(t):
        return True
    if "Creature" in (card.get("type_line") or ""):
        try:
            strong = float(card.get("power") or 0) >= 3
        except (TypeError, ValueError):
            strong = True      # poder variable (*, X)
        return strong or "{X}" in (card.get("mana_cost") or "") or "flying" in t.lower()
    return False


def mechs_of(card: dict | None, mechanics: set[str]) -> set[str]:
    t = _text(card)
    return {m for m in mechanics if m in _RX_MECH and _RX_MECH[m].search(t)}


_M1_OWN = re.compile(r"-1/-1 counters? on (?:it|itself|this creature|each creature|all creatures|each other creature|"
                     r"(?:each|target) creature you control|creatures you control)|enters with [^.]*-1/-1|"
                     r"(?:each|all) (?:other )?creatures? get -", re.I)


def resources_of(card: dict | None) -> set[str]:
    t = _text(card)
    out = {k for k, rx in _RX_RES.items() if rx.search(t)}
    if "contadores_m1" in out and _M1_OWN.search(t) and not re.search(r"opponents? controls?", t, re.I):
        out.discard("contadores_m1")    # −1/−1 a las propias o a todas: no es el plan de veneno, gasta criaturas propias
        out.add("criaturas")
    return out


def strategy_tags(plan: dict, mechanics: set[str]) -> set[str]:
    out: set[str] = set()
    for w in plan["wins"]:
        out |= WIN_TAGS.get(w, set())
    for m in mechanics:
        out |= MECH_TAGS.get(m, set())
    return out


def want_tags(plan: dict) -> set[str]:
    out: set[str] = set()
    for w in plan["wants"]:
        out |= WANTS.get(w, ("", set()))[1]
    return out


def ignored_drawbacks(plan: dict | None) -> set[str]:
    out: set[str] = set()
    for r in (plan or {}).get("spends", []):
        out |= RESOURCE_DRAWBACKS.get(r, set())
    return out


def _wins(plan: dict) -> set[str]:
    """Relojes efectivos: en un mazo de combate, los remates grandes también son combate."""
    w = set(plan["wins"])
    return w | {"remates"} if "combate" in w else w


def fit(card: dict | None, plan: dict, mechanics: set[str], has_role, cmd_hit: bool, extra_ok: bool = False,
        tribe: set[str] | None = None) -> dict:
    """`has_role`: bool o el conjunto de funciones de la carta (Ramp sola no salva a una criatura fuera del plan)."""
    roles = set(has_role) if isinstance(has_role, (set, list, tuple, frozenset)) else None
    has_role = bool(has_role)
    """Encaje de una carta con el plan: puntaje extra, motivos (+/−) y si queda fuera del plan (con motivo)."""
    w, m, res = wins_of(card), mechs_of(card, mechanics), resources_of(card)
    hits_w = sorted(w & _wins(plan))
    hits_m = sorted(m)
    score, why = 0.0, []
    if hits_w:
        score += PLAN_W
        why.append(("empuja el plan: " + ", ".join(WINS[x][0].lower() for x in hits_w), True))
    if hits_m:
        score += PLAN_W * 0.6 * len(hits_m)
        why.append(("mecánica clave: " + ", ".join(hits_m), True))
    for r in sorted(res):
        if r in plan["spends"]:
            score += RESOURCE_W
            why.append((f"usa {RESOURCES[r][0].lower()}, que el mazo gasta", True))
        elif r in plan["protects"]:
            score -= RESOURCE_W
            why.append((f"gasta {RESOURCES[r][0].lower()}, que el mazo cuida", False))
    other = w - _wins(plan) - {"combo"}
    names = {k: v[0].lower() for k, v in WINS.items()}
    func = has_role or bool(_RX_FUNC.search(_text(card)))
    # Para dejar entrar una criatura fuera del plan, Ramp no alcanza (Firebending, sacrificar un Goblin…)
    strong_func = (bool(roles - {"ramp"}) if roles is not None else has_role) or \
        bool(_RX_FUNC.search(re.sub(r"\badd \{[^.]*", "", _text(card), flags=re.I)))
    tl = (card or {}).get("type_line") or ""
    t_name = "/".join(sorted(tribe or []))
    in_tribe = bool(tribe) and (any(t in tl for t in tribe) or "changeling" in _text(card).lower()
                                or any(t.lower() in _text(card).lower() for t in tribe))
    if tribe and not in_tribe and not strong_func and not (w & _wins(plan) - {"remates", "combate"}):
        if "Creature" in tl:
            return {"score": 0.0, "why": [(f"no es {t_name}", False)], "off": f"criatura que no es {t_name}", "plan_hit": False}
        if _TOKENS_NO_INFECT.search(_text(card)):
            return {"score": 0.0, "why": [(f"crea fichas que no son {t_name}", False)], "off": f"crea fichas que no son {t_name}",
                    "plan_hit": False}
    if "veneno" in plan["wins"]:
        other.discard("combate")    # potenciar y atacar también sirve al veneno (infectar hace daño en combate)
        if not w & {"veneno"}:
            if _TOKENS_NO_INFECT.search(_text(card)):
                other.add("fichas")     # criaturas sin infectar: otro reloj
                names["fichas"] = "fichas sin infectar"
            elif "Creature" in ((card or {}).get("type_line") or "") and not strong_func and "combate" not in w:
                other.add("criaturas")  # criatura sin infectar que solo ataca (Zuko en Ingris)
                names["criaturas"] = "criatura sin infectar"
    others = sorted(other)
    uses = bool(res & set(plan["spends"]))
    weak = "combate" in plan["wins"] and combat_ok(card)
    off = None
    if plan["wins"] and not hits_w and not hits_m and not uses and not extra_ok and not (card or {}).get("is_land"):
        if others and ({"fichas", "criaturas"} & set(others) or not (func or cmd_hit)):
            # Fichas sin infectar en un mazo de veneno: ni activar al comandante la salva (Firebender en Ingris)
            off = "empuja otro reloj (" + ", ".join(names[x] for x in others) + ")"
        elif not others and not func and not cmd_hit and not weak:
            off = "no empuja el plan ni cumple una función"
    return {"score": round(score, 2), "why": why, "off": off, "plan_hit": bool(hits_w or hits_m)}


def piece(card: dict | None, name: str, plan: dict | None, mechanics: set[str]) -> bool:
    """Pieza del plan: no se propone para salir."""
    if not plan:
        return False
    if name in plan["protected"]:
        return True
    return bool(wins_of(card) & _wins(plan) - {"combate", "combo"}) or bool(mechs_of(card, mechanics))
