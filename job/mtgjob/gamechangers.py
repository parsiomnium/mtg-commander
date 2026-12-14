"""Game Changers y brackets según el anuncio oficial del 14-12-2026 (Commander Brackets Beta Update).

Scryfall puede tardar en reflejar la lista: estas correcciones mandan sobre su marca `game_changer`.
Mantener igual a `web/server/utils/gamechangers.ts`.
"""
UPDATED = "2026-12-14"
ADDED = {"Griselbrand", "Sylvan Primordial", "Entomb", "Demonic Consultation", "Tainted Pact", "Displacer Kitten",
         "Mana Drain", "Mox Opal", "Mox Amber", "Gemstone Caverns"}
REMOVED = {"Biorhythm", "Coalition Victory", "Consecrated Sphinx", "Panoptic Mirror"}
NEVER = {"Sol Ring"}  # un Sol Ring por mazo, no es Game Changer
FAST_MANA = {"Ancient Tomb", "Chrome Mox", "Gaea's Cradle", "Gemstone Caverns", "Grim Monolith", "Lion's Eye Diamond",
             "Mana Vault", "Mishra's Workshop", "Mox Amber", "Mox Diamond", "Mox Opal", "Serra's Sanctum"}
KNOWN = {  # categorías conocidas del anuncio; el resto se deduce de la función de la carta
    "Entomb": "Tutores", "Demonic Consultation": "Tutores", "Tainted Pact": "Tutores",
    "Mana Drain": "Disrupción", "Griselbrand": "Ventaja de recursos", "Sylvan Primordial": "Ventaja de recursos",
    "Displacer Kitten": "Piezas de combo",
}

# n: (nombre, Game Changers máx., maná rápido máx., combos de 2 cartas, turnos extra máx., destrucción masiva de tierras)
BRACKETS = {
    1: ("Exhibition", 0, 0, False, 1, False),
    2: ("Battlecruiser", 0, 0, False, 1, False),
    3: ("Clash", 3, 0, False, 1, False),
    4: ("High-Power", 6, 3, True, None, False),
    5: ("Unlimited", None, None, True, None, True),
}


def is_gc(name: str, flag) -> bool:
    if name in NEVER or name in REMOVED:
        return False
    return name in ADDED or bool(flag)


def category(name: str, roles: list[str] | None = None) -> str:
    if name in FAST_MANA:
        return "Maná rápido permanente"
    if name in KNOWN:
        return KNOWN[name]
    roles = roles or []
    if "tutores" in roles:
        return "Tutores"
    if "counters" in roles:
        return "Disrupción"
    return "Ventaja de recursos" if ("robo" in roles or "ramp" in roles) else "—"


def allows_gc(bracket: int, gc_now: int, fast_now: int, name: str) -> bool:
    """¿Cabe un Game Changer más en un mazo que se juega en este bracket?"""
    _, gmax, fmax, *_ = BRACKETS.get(bracket, BRACKETS[5])
    if gmax is not None and gc_now >= gmax:
        return False
    if name in FAST_MANA and fmax is not None and fast_now >= fmax:
        return False
    return True
