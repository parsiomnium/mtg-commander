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
    "pierde vida": r"\blose (?:\d+|x|\w+) life|\bpay \d+ life|\blose life equal",
    "descarta": r"(?<!player )(?<!opponent )(?<!then )\bdiscards?\b",
    "se sacrifica": r"sacrifice (?:~|this|it)\b",
    "se va al fondo": r"on the bottom of (?:its owner's|your) library",
    "entra girada": r"enters (?:the battlefield )?tapped",
    "beneficia al rival": r"(?:its|that \w+'s) controller (?:may )?(?:gains?|search|creates?|draws?|puts?|scry|investigates)|"
                          r"that player (?:may )?(?:gains?|draws?|creates?|search|puts?)|each opponent (?:may )?(?:draws?|gains?|creates?)",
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


_N = r"(a|an|one|two|three|four|five)"
_MAIN = {
    "counter": re.compile(r"counter target ([a-z ,]*?)spell( unless its controller pays \{\d\})?\."),
    "removal": re.compile(r"(exile|destroy) target ([a-z ,-]+?)\."),
    "bounce": re.compile(r"return target ([a-z ,-]+?) to its owner's hand\."),
    "tutor": re.compile(r"search your library for (?:a|an) ([a-z ,-]*?)card,(?: reveal it,)? (?:and )?put (?:it|that card) "
                        r"(into your hand|on top of your library|onto the battlefield)(?:, then shuffle| then shuffle)?\."),
    "draw": re.compile(r"(?:you )?draws? " + _N + r" cards?\."),
    "rock": re.compile(r"\{t\}: add ([^.]+)\."),
}


def sentences(card: dict) -> list[str]:
    out = []
    for line in clean(card).lower().split("\n"):
        for s in re.split(r"(?<=\.)\s+", line.strip()):
            s = s.strip()
            if s and s not in ("then shuffle.", "shuffle."):
                out.append(s if s.endswith(".") else s + ".")
    return out


def _main(card: dict) -> tuple[str, dict, int] | None:
    """Habilidad principal leída entera (oración exacta): tipo, datos e índice de la oración."""
    t = _types(card)
    spell = "Instant" in t or "Sorcery" in t
    rock = "Artifact" in t and "Creature" not in t
    for i, s in enumerate(sentences(card)):
        if spell and (m := _MAIN["counter"].fullmatch(s)):
            return "counter", {"scope": m.group(1).strip() or "any", "soft": bool(m.group(2))}, i
        if spell and (m := _MAIN["removal"].fullmatch(s)):
            return "removal", {"rank": 3 if m.group(1) == "exile" else 2, "scope": _scope(m.group(2))}, i
        if spell and (m := _MAIN["bounce"].fullmatch(s)):
            return "removal", {"rank": 1, "scope": _scope(m.group(1))}, i
        if spell and (m := _MAIN["tutor"].fullmatch(s)):
            what = m.group(1).strip()
            if "land" in what:
                return None                                   # buscar tierras = ramp, no tutor
            dest = {"on top of your library": 1, "into your hand": 2, "onto the battlefield": 3}[m.group(2)]
            return "tutor", {"scope": what or "any", "dest": dest}, i
        if spell and (m := _MAIN["draw"].fullmatch(s)):
            return "draw", {"n": NUM[m.group(1)]}, i
        if rock and _MAIN["rock"].fullmatch(s):
            n, colors = 0, set()
            for s2 in sentences(card):                        # todas las habilidades «{T}: Add…» juntas
                if not (m := _MAIN["rock"].fullmatch(s2)):
                    continue
                add = m.group(1)
                if re.search(r"\bx\b|for each|where", add):
                    return None                               # maná variable: no se compara
                any_c = "any color" in add
                colors |= set("WUBRG") if any_c else {c for c in "WUBRG" if "{" + c.lower() + "}" in add}
                n = max(n, 1 if any_c or " or " in add else max(1, len(re.findall(r"\{[wubrgc]\}", add))))
            return "rock", {"n": n, "colors": colors}, i
        if (m := re.search(r"whenever you cast (?:a|an) ([a-z ]+?) spell, (?:you may )?draw a card\.$", s)):
            return "engine", {"trigger": m.group(1).strip()}, i
    return None


def category(card: dict) -> tuple[str, dict] | None:
    """Tipo de carta comparable y sus datos; None = no se compara (demasiado distinta para leerla bien)."""
    if not card or card.get("is_land"):
        return None
    if re.search(r"choose (?:one|two)|\bkicker\b|\boverload\b|\bentwine\b|\bbuyback\b|\bflashback\b|//", (card.get("oracle_text") or "") + (card.get("name") or ""), re.I):
        return None                                           # modales o con modos extra: no se leen bien
    m = _main(card)
    return (m[0], m[1]) if m else None


def extras(card: dict) -> set[str]:
    """Oraciones que no son la habilidad principal."""
    m = _main(card)
    if m and m[0] == "rock":
        return {s for s in sentences(card) if not _MAIN["rock"].fullmatch(s)}
    return {s for i, s in enumerate(sentences(card)) if not m or i != m[2]}


def mana_value(card: dict) -> float:
    cost = card.get("mana_cost") or ""
    if not cost:
        return float(card.get("cmc") or 0)
    n = 0
    for sym in re.findall(r"\{([^}]+)\}", cost):
        n += int(sym) if sym.isdigit() else (0 if sym in ("X", "Y") else 1)
    return float(n)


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


def compare(c_in: dict, c_out: dict, deck_cards: list[dict], identity: str, ignore: set[str] = frozenset()) -> dict | None:
    """Devuelve {bonus, why, confidence, category} si `c_in` es mejor que `c_out` sin perder nada; si no, None."""
    cat_in, cat_out = category(c_in), category(c_out)
    if not cat_in or not cat_out or cat_in[0] != cat_out[0]:
        return None
    kind, a, b = cat_in[0], cat_in[1], cat_out[1]
    # Habilidad por habilidad: todo lo extra de la que sale tiene que estar también en la que entra
    ex_in, ex_out = extras(c_in), extras(c_out)
    if any(not any(rx.search(x) for rx in _DRAW_RX.values()) for x in ex_out - ex_in):
        return None                                            # solo puede faltar lo que era desventaja
    # Nada que perder: desventajas, restricciones, velocidad, colores, costo
    d_in, d_out = drawbacks(c_in) - ignore, drawbacks(c_out) - ignore   # lo que el plan gasta no es desventaja
    if d_in - d_out or narrow(c_in) - narrow(c_out):
        return None
    if fast(c_out) and not fast(c_in):
        return None
    p_in, p_out = pips(c_in), pips(c_out)
    if any(p_in[c] > p_out[c] for c in "WUBRG"):
        return None
    cmc_in, cmc_out = mana_value(c_in), mana_value(c_out)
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
    confident = strict and kind != "engine" and not (ex_in - ex_out)
    return {"bonus": bonus, "why": why, "confidence": "alta" if confident else "revisar", "category": kind}
