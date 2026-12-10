"""Mejora directa: ¿una carta hace lo mismo que otra del mazo y además es mejor?

Solo compara tipos de carta donde el texto se puede leer con confianza (removal de un objetivo,
contrahechizos, tutores, robo directo, piedras de maná y motores de robo por lanzar hechizos).
Para cada tipo hay un comparador propio: alcance, fuerza, destino, cantidad… Además:
- no puede tener desventajas que la otra no tiene (exiliar la biblioteca, sacrificarse, perder vida…);
- no puede tener restricciones nuevas (no artefacto, solo hechizos que no son criatura…);
- no puede pedir más símbolos de un color ni ser más lenta (conjuro en vez de instantáneo);
- los motores se miden con cuántas veces se activarían en ese mazo.
"""
from __future__ import annotations

import re

NUM = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "x": 3}

DRAWBACKS = {
    "exilia cartas propias": r"exile the top \w+ cards? of your library",
    "pierde vida": r"\byou lose \d+ life|\bpay \d+ life|\blose life equal",
    "descarta": r"\bdiscard",
    "se sacrifica": r"sacrifice (?:~|this|it)\b",
    "se va al fondo": r"on the bottom of (?:its owner's|your) library",
    "entra girada": r"enters (?:the battlefield )?tapped",
    "beneficia al rival": r"(?:its|that creature's|that permanent's) controller (?:gains|may search|creates|draws|searches)|"
                          r"that player (?:gains|draws|creates|may search)",
    "costo adicional": r"as an additional cost",
    "solo una vez": r"once each turn|activate only once|activate only as a sorcery",
    "te hace daño": r"deals \d+ damage to you",
    "muestra la carta": r"\breveal (?:it|that card)",
}
_DRAW_RX = {k: re.compile(v, re.I) for k, v in DRAWBACKS.items()}

NARROW = re.compile(r"\bnon(?:creature|artifact|land|black|white|blue|red|green|token|legendary)\b|instant or sorcery|"
                    r"with mana value|power \d+ or (?:greater|less)|toughness \d+ or|\btapped creature|\battacking\b|"
                    r"\bblocking\b|that attacked|\bcreature spell\b|\bnoncommander\b|you don't control|an opponent controls", re.I)


def clean(card: dict) -> str:
    """Texto sin recordatorios y con el nombre propio como «~»."""
    text = re.sub(r"\([^)]*\)", "", card.get("oracle_text") or "")
    for part in (card.get("name") or "").split(" // "):
        if part:
            text = text.replace(part, "~")
    return text.replace("this creature", "~").replace("this artifact", "~").replace("this enchantment", "~")


def drawbacks(card: dict) -> set[str]:
    t = clean(card)
    return {k for k, rx in _DRAW_RX.items() if rx.search(t)}


def narrow(card: dict) -> set[str]:
    return {m.lower() for m in NARROW.findall(clean(card))}


def pips(card: dict) -> dict[str, int]:
    cost = card.get("mana_cost") or ""
    return {c: cost.count("{" + c + "}") + sum(1 for h in re.findall(r"\{(\w)/(\w)\}", cost) if c in h) for c in "WUBRG"}


def _types(card: dict) -> str:
    return card.get("type_line") or ""


def fast(card: dict) -> bool:
    return "Instant" in _types(card) or bool(re.search(r"\bflash\b", clean(card), re.I))


SCOPE_WORDS = ("creature", "artifact", "enchantment", "planeswalker", "land", "battle")


def _scope(phrase: str) -> set[str]:
    p = phrase.lower()
    if "nonland permanent" in p:
        return {"creature", "artifact", "enchantment", "planeswalker", "battle"}
    if "permanent" in p:
        return set(SCOPE_WORDS)
    return {w for w in SCOPE_WORDS if w in p}


def category(card: dict) -> tuple[str, dict] | None:
    """Tipo de carta comparable y sus datos; None = no se compara (demasiado distinta para leerla bien)."""
    if not card or card.get("is_land"):
        return None
    t, text = _types(card), clean(card)
    low = text.lower()
    spell = "Instant" in t or "Sorcery" in t
    if spell and re.search(r"(?:destroy|exile) (?:all|each)|all creatures get -|each creature", low):
        return None                                           # wipes: demasiado variados
    if spell and (m := re.search(r"counter target ([a-z ,]*?)spell", low)):
        return "counter", {"scope": m.group(1).strip() or "any", "soft": "unless its controller pays" in low}
    if spell and (m := re.search(r"\b(exile|destroy) target ([a-z ,-]+?)(?:\.|,| an opponent| you don't| with| that)", low)):
        return "removal", {"rank": 3 if m.group(1) == "exile" else 2, "scope": _scope(m.group(2))}
    if spell and (m := re.search(r"return target ([a-z ,-]+?) to (?:its|their) owner's hand", low)):
        return "removal", {"rank": 1, "scope": _scope(m.group(1))}
    if spell and (m := re.search(r"search your library for (?:a|an) ([a-z ,-]*?)card(?:s)?[^.]*?(into your hand|on top of your library|onto the battlefield)", low)):
        what = m.group(1).strip()
        if "land" in what:
            return None                                       # buscar tierras = ramp, no tutor
        dest = {"on top of your library": 1, "into your hand": 2, "onto the battlefield": 3}[m.group(2)]
        return "tutor", {"scope": what or "any", "dest": dest}
    if spell and (m := re.search(r"\bdraws? (a|an|one|two|three|four|five|x) cards?", low)) and "target" not in low:
        return "draw", {"n": NUM[m.group(1)]}
    if "Artifact" in t and "Creature" not in t and (m := re.search(r"\{t\}: add ([^.]+)", low)):
        add = m.group(1)
        any_c = "any color" in add
        colors = set("WUBRG") if any_c else {c for c in "WUBRG" if "{" + c.lower() + "}" in add}
        n = 1 if any_c or " or " in add else max(1, len(re.findall(r"\{[wubrgc]\}", add)))
        return "rock", {"n": n, "colors": colors}
    if (m := re.search(r"whenever you cast (?:a|an) ([a-z ]+?) spell,[^.]*\bdraw", low)):
        return "engine", {"trigger": m.group(1).strip()}
    return None


def _count_trigger(trigger: str, deck_cards: list[dict]) -> int:
    """Cuántas cartas del mazo activarían «whenever you cast a <trigger> spell»."""
    alts = [a.split() for a in trigger.lower().split(" or ")]
    n = 0
    for c in deck_cards:
        t = _types(c).lower()
        if "land" in t:
            continue
        for words in alts:
            pos = [w for w in words if not w.startswith("non")]
            neg = [w[3:] for w in words if w.startswith("non")]
            if all(w in t for w in pos) and not any(w in t for w in neg):
                n += 1
                break
    return n


def compare(c_in: dict, c_out: dict, deck_cards: list[dict], identity: str) -> dict | None:
    """Devuelve {bonus, why, confidence, category} si `c_in` es mejor que `c_out` sin perder nada; si no, None."""
    cat_in, cat_out = category(c_in), category(c_out)
    if not cat_in or not cat_out or cat_in[0] != cat_out[0]:
        return None
    kind, a, b = cat_in[0], cat_in[1], cat_out[1]
    # Habilidad por habilidad: cada habilidad extra de la que sale tiene que estar también en la que entra
    lines_in = {ln.strip().lower() for ln in clean(c_in).split("\n") if ln.strip()}
    for ln in (x.strip() for x in clean(c_out).split("\n")):
        if not ln:
            continue
        sub = category({**c_out, "oracle_text": ln, "name": ""})
        if sub and sub[0] == kind:
            continue                                           # es la habilidad principal: se compara abajo
        if ln.lower() not in lines_in:
            return None
    # Nada que perder: desventajas, restricciones, velocidad, colores, costo
    d_in, d_out = drawbacks(c_in), drawbacks(c_out)
    if d_in - d_out or narrow(c_in) - narrow(c_out):
        return None
    if fast(c_out) and not fast(c_in):
        return None
    p_in, p_out = pips(c_in), pips(c_out)
    if any(p_in[c] > p_out[c] for c in "WUBRG"):
        return None
    cmc_in, cmc_out = c_in.get("cmc") or 0, c_out.get("cmc") or 0
    if cmc_in > cmc_out or "{X}" in (c_in.get("mana_cost") or "") or "{X}" in (c_out.get("mana_cost") or ""):
        return None
    why, bonus, strict = [], 0.0, False
    # Comparación propia de cada tipo
    if kind == "removal":
        if a["rank"] < b["rank"] or not b["scope"] <= a["scope"]:
            return None
        if a["rank"] > b["rank"]:
            why.append("exilia en vez de destruir" if a["rank"] == 3 and b["rank"] == 2 else "saca la amenaza de forma más definitiva")
            bonus += 8; strict = True
        if a["scope"] > b["scope"]:
            why.append("puede sacar más tipos de permanente"); bonus += 8; strict = True
    elif kind == "counter":
        if b["scope"] == "any" and a["scope"] != "any":
            return None
        if b["scope"] != "any" and a["scope"] not in ("any", b["scope"]):
            return None
        if a["soft"] and not b["soft"]:
            return None
        if a["scope"] == "any" and b["scope"] != "any":
            why.append("contrarresta cualquier hechizo"); bonus += 8; strict = True
        if b["soft"] and not a["soft"]:
            why.append("contrarresta sin dejar pagar"); bonus += 8; strict = True
    elif kind == "tutor":
        if b["scope"] == "any" and a["scope"] != "any":
            return None
        if b["scope"] != "any" and a["scope"] not in ("any", b["scope"]):
            return None
        if a["dest"] < b["dest"]:
            return None
        if a["scope"] == "any" and b["scope"] != "any":
            why.append("busca cualquier carta"); bonus += 8; strict = True
        if a["dest"] > b["dest"]:
            why.append("la deja en un lugar mejor"); bonus += 6; strict = True
    elif kind == "draw":
        if a["n"] < b["n"]:
            return None
        if a["n"] > b["n"]:
            why.append(f"roba {a['n']} en vez de {b['n']}"); bonus += 8 * (a["n"] - b["n"]); strict = True
    elif kind == "rock":
        rel = set(identity) or set("WUBRG")
        if a["n"] < b["n"] or not (b["colors"] & rel) <= (a["colors"] & rel):
            return None
        if a["n"] > b["n"]:
            why.append(f"da {a['n']} maná en vez de {b['n']}"); bonus += 10; strict = True
        if (a["colors"] & rel) > (b["colors"] & rel):
            why.append("da más colores del mazo"); bonus += 6; strict = True
    elif kind == "engine":
        n_in, n_out = _count_trigger(a["trigger"], deck_cards), _count_trigger(b["trigger"], deck_cards)
        if n_in < n_out * 1.2 or n_in - n_out < 3:
            return None
        why.append(f"se activa con {n_in} cartas del mazo en vez de {n_out}"); bonus += min(20, n_in - n_out)
    if cmc_in < cmc_out:
        why.insert(0, f"cuesta {cmc_out - cmc_in:g} menos"); bonus += 8 * (cmc_out - cmc_in); strict = True
    gone = d_out - d_in
    if gone:
        why.append("sin la desventaja: " + ", ".join(sorted(gone))); bonus += 6 * len(gone); strict = True
    if fast(c_in) and not fast(c_out):
        why.append("es instantáneo"); bonus += 5
    if not why:
        return None
    confident = strict and kind != "engine"
    return {"bonus": bonus, "why": why, "confidence": "alta" if confident else "revisar", "category": kind}
