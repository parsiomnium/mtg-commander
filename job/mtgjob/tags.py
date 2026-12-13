"""Etiquetas de estrategia por texto de reglas, para medir el encaje de una carta con la estrategia del mazo
y con su comandante aunque EDHREC no tenga datos (cartas nuevas o poco jugadas)."""
from __future__ import annotations

import re
import unicodedata

# etiqueta -> (patrón sobre el texto en minúsculas, descripción corta para la web)
TAGS: dict[str, tuple[str, str]] = {
    "lifegain": (r"\byou gain \d+ life|\bgain \d+ life|\bgains? (?:that much|x) life|\blifelink\b|you gain life equal|"
                 r"(?<!whenever )(?<!if )\byou gain life (?:and|equal)|\bcreate (?:a|an|two|three|x|that many) food tokens?", "gana vida"),
    "lifegain_payoff": (r"whenever you gain life|if you would gain life|you've gained life|life total", "aprovecha ganar vida"),
    "tokens": (r"\bcreate[^.]*\btokens?\b", "crea fichas"),
    "anthem": (r"creatures you control (?:get|have) \+|other creatures you control get \+|creature tokens you control get", "potencia las criaturas"),
    "go_wide_payoff": (r"for each (?:other )?creature you control|number of creatures you control|creatures you control have", "escala con las criaturas"),
    "etb_creature": (r"whenever (?:another |a )?(?:nontoken )?creature (?:you control )?enters", "aprovecha criaturas que entran"),
    "counters": (r"\+1/\+1 counters?", "contadores +1/+1"),
    "proliferate": (r"\bproliferate\b", "prolifera"),
    "infect": (r"\binfect\b|\btoxic\b|poison counters?", "infectar / veneno"),
    "sacrifice": (r"sacrifice (?:a|another|an?) (?:creature|token)|whenever (?:a|another) creature you control dies", "sacrificio"),
    "attack": (r"whenever (?:a|another|one or more) creatures? you control attacks?|whenever .{0,30} attacks|\bhaste\b", "aprovecha ataques"),
    "flying": (r"\bflying\b", "vuela"),
    "big": (r"power (?:5|6|7|8|9|10) or greater|creature spells? (?:you cast )?(?:with|that has) (?:power|mana value) [4-9]", "criaturas grandes"),
}
_RX = {k: re.compile(p) for k, (p, _) in TAGS.items()}
LABELS = {k: d for k, (_, d) in TAGS.items()}

# familias: dos etiquetas de la misma familia se potencian entre sí
FAMILIES = [
    {"lifegain", "lifegain_payoff"},
    {"tokens", "anthem", "go_wide_payoff", "etb_creature", "sacrifice"},
    {"counters", "proliferate", "infect"},
    {"attack", "tokens", "anthem"},
    {"big"},
    {"flying"},
]

# palabras en el nombre de una estrategia de EDHREC o en la nota de la usuaria -> etiquetas que la sirven
STRATEGY_WORDS: list[tuple[tuple[str, ...], set[str]]] = [
    (("lifegain", "life gain", "ganar vida", "vida"), {"lifegain", "lifegain_payoff"}),
    (("token", "go wide", "go-wide", "wide", "ficha", "fichas", "desechables"), {"tokens", "anthem", "go_wide_payoff", "etb_creature"}),
    (("+1/+1", "counters", "contadores"), {"counters", "proliferate"}),
    (("proliferat", "proliferar"), {"proliferate", "counters", "infect"}),
    (("infect", "poison", "toxic", "infectar", "veneno"), {"infect", "proliferate"}),
    (("aristocrat", "sacrific"), {"sacrifice", "tokens"}),
    (("aggro", "attack", "combat", "atacar", "ataque", "voltron"), {"attack", "anthem"}),
    (("flyer", "flying", "voladores"), {"flying"}),
    (("big", "stompy", "grandes", "dinosaur"), {"big"}),
]


def _plain(s: str) -> str:
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def card_tags(card: dict | None) -> set[str]:
    if not card:
        return set()
    text = (card.get("oracle_text") or "").lower()
    return {k for k, rx in _RX.items() if rx.search(text)}


def strategy_tags(names: list[str], note: str | None) -> set[str]:
    """Etiquetas que sirven a las estrategias elegidas (nombres de EDHREC) y a la nota escrita por la usuaria."""
    hay = " | ".join(_plain(n) for n in names) + " | " + _plain(note or "")
    out: set[str] = set()
    for words, tags in STRATEGY_WORDS:
        if any(w in hay for w in words):
            out |= tags
    return out


def related(tags: set[str]) -> set[str]:
    """Todas las etiquetas que se potencian con alguna de estas."""
    out = set()
    for fam in FAMILIES:
        if fam & tags:
            out |= fam
    return out


def commander_match(card_t: set[str], commander_t: set[str]) -> set[str]:
    """Etiquetas de la carta que activan o aprovechan al comandante (misma familia, sin contar «vuela»)."""
    # Solo lo que el comandante «aprovecha» (ganar vida, ataques, criaturas que entran…), no lo que solo produce.
    rel = related(commander_t - {"flying", "tokens", "lifegain"})
    return (card_t & rel) - {"flying"}
