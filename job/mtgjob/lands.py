"""Calidad de tierras para «Mejora de tierra» (mismo criterio que `web/server/utils/manaplan.ts` → landTier).

Tier 1 = entra enderezada · 2 = condición fácil · 3 = condición difícil · 4 = siempre girada.
"""
from __future__ import annotations

import re

BASIC_TYPES = ("Plains", "Island", "Swamp", "Mountain", "Forest")
BASIC_OF = {"Plains": "W", "Island": "U", "Swamp": "B", "Mountain": "R", "Forest": "G"}


def tier(text: str | None, basic_types: dict[str, int], basics: int) -> tuple[int, str]:
    t = (text or "").replace("\n", " ")
    if not re.search(r"enters( the battlefield)? tapped|it enters tapped", t, re.I):
        return 1, "entra enderezada"
    if re.search(r"unless you have two or more opponents", t, re.I):
        return 1, "con 2+ oponentes entra enderezada"
    if re.search(r"you may pay 2 life", t, re.I):
        return 2, "enderezada pagando 2 vidas"
    if re.search(r"unless you control two or more basic lands", t, re.I):
        return (2, f"enderezada con 2 básicas ({basics} en el mazo)") if basics >= 10 else (3, "pide 2 básicas y el mazo tiene pocas")
    if re.search(r"unless you control two or more other lands", t, re.I):
        return 2, "enderezada desde el turno 3"
    if re.search(r"unless you control two or fewer other lands", t, re.I):
        return 3, "girada desde el turno 4"
    m = re.search(r"unless you control an? (\w+)(?: or an? (\w+))?", t, re.I)
    if m and m.group(1) in BASIC_TYPES:
        n = basic_types.get(m.group(1), 0) + (basic_types.get(m.group(2), 0) if m.group(2) else 0)
        return (2, "enderezada casi siempre (check land)") if n >= 12 else (3, "enderezada solo a veces (check land)")
    if re.search(r"unless", t, re.I):
        return 3, "enderezada con condición"
    return 4, "siempre entra girada"


def useful(produced: str | None, identity: str) -> set[str]:
    return set(produced or "") & set(identity)


# Tierras con desventajas que no se proponen (se sacrifican, rebotan otra tierra, etc.)
_BAD = re.compile(r"sacrifice (this|~)|return a land you control|sacrifice it|enters tapped\. .*sacrifice|"
                  r"doesn't untap|deals? \d+ damage to you(?! for)|spend this mana only|could produce|"
                  r"pay \{\d\}|\{[^}]+\}, \{t\}: add|activate only if|pay \d+ life: add", re.I)


def bad(text: str | None) -> bool:
    return bool(_BAD.search(text or ""))


# Oraciones que no cambian lo que hace una tierra de colores (todo lo demás = tierra utilitaria: no se saca)
_PLAIN = re.compile(r"^\(?\{t\}: add [^.]*\.\)?$|^(this land|~|it) enters (the battlefield )?tapped.*$|^as (this land|~) enters.*$|"
                    r"^when (this land|~) enters, you gain 1 life\.$|^cycling \{.*$|^\(\{t\}: add [^)]*\)$", re.I)


def plain(text: str | None, name: str = "") -> bool:
    """Tierra que solo da maná de colores (sin otra habilidad útil): se puede reemplazar por otra mejor."""
    t = (text or "").replace(name, "~") if name else (text or "")
    for line in t.split("\n"):
        for s in re.split(r"(?<=\.)\s+(?=[A-Z({])", line.strip()):
            if s and not _PLAIN.match(s.strip()):
                return False
    return True
