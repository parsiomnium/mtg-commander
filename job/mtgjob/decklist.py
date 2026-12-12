"""Lectura de listas exportadas de Moxfield y diferencias entre versiones.

La misma lógica existe en TypeScript (web/server/utils/decklist.ts). Los dos
lados se prueban con los mismos casos.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

_LINE = re.compile(r"^\s*(\d+)\s*x?\s+(.+?)\s*$", re.IGNORECASE)
_SET_SUFFIX = re.compile(r"\s+\([A-Za-z0-9]{2,6}\)\s+\S+(\s+\*[A-Z]\*)*\s*$")
_MARKERS = re.compile(r"(\s+\*[A-Z]\*)+\s*$")
_IGNORED_HEADERS = {"sideboard", "maybeboard", "considering", "tokens", "token"}
_COMMANDER_HEADERS = {"commander", "commanders"}
_MAIN_HEADERS = {"deck", "main", "mainboard", "companion"}


def normalize_name(name: str) -> str:
    name = _SET_SUFFIX.sub("", name)
    name = _MARKERS.sub("", name).strip()
    # «Fire/Ice» → «Fire // Ice»; un «//» pegado es parte del nombre real (SP//dr, Piloted by Peni)
    if "//" not in name and name.count("/") == 1:
        name = " // ".join(part.strip() for part in name.split("/"))
    return name


@dataclass
class ParsedDeck:
    commanders: list[str] = field(default_factory=list)
    main: dict[str, int] = field(default_factory=dict)
    ignored: dict[str, int] = field(default_factory=dict)
    unparsed: list[str] = field(default_factory=list)

    @property
    def total(self) -> int:
        return sum(self.main.values()) + len(self.commanders)

    def all_cards(self) -> dict[str, int]:
        cards = dict(self.main)
        for c in self.commanders:
            cards[c] = cards.get(c, 0) + 1
        return cards


def _header(line: str) -> str | None:
    word = line.strip().rstrip(":").strip().lower()
    if line.strip().endswith(":") or word in _IGNORED_HEADERS | _COMMANDER_HEADERS | _MAIN_HEADERS:
        return word
    return None


def parse(text: str) -> ParsedDeck:
    """Separa comandante(s), cartas principales y secciones ignoradas.

    Moxfield (texto plano) pone el comandante solo, después de la última línea
    en blanco. Las secciones SIDEBOARD/CONSIDERING se ignoran.
    """
    blocks: list[tuple[str, list[tuple[int, str]]]] = []
    section = "main"
    current: list[tuple[int, str]] = []
    deck = ParsedDeck()

    def flush():
        nonlocal current
        if current:
            blocks.append((section, current))
        current = []

    for raw in text.replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        if not line or line.startswith("//") or line.startswith("#"):
            flush()
            if not line and section in _IGNORED_HEADERS:
                section = "after-ignored"
            continue
        head = _header(line)
        if head is not None and not _LINE.match(line):
            flush()
            if head in _IGNORED_HEADERS:
                section = head
            elif head in _COMMANDER_HEADERS:
                section = "commander"
            else:
                section = "main"
            continue
        m = _LINE.match(line)
        if not m:
            deck.unparsed.append(line)
            continue
        current.append((int(m.group(1)), normalize_name(m.group(2))))
    flush()

    explicit_commander = any(s == "commander" for s, _ in blocks)
    main_blocks = [(s, b) for s, b in blocks if s not in _IGNORED_HEADERS]
    if not explicit_commander:
        # Último bloque corto separado por línea en blanco = comandante(s).
        candidates = [i for i, (s, b) in enumerate(main_blocks) if s in ("main", "after-ignored")]
        if len(candidates) >= 2:
            last = candidates[-1]
            s, b = main_blocks[last]
            if 1 <= len(b) <= 2 and all(q == 1 for q, _ in b):
                main_blocks[last] = ("commander", b)

    for s, b in blocks:
        if s in _IGNORED_HEADERS:
            for q, n in b:
                deck.ignored[n] = deck.ignored.get(n, 0) + q
    for s, b in main_blocks:
        for q, n in b:
            if s == "commander":
                deck.commanders.append(n)
            else:
                deck.main[n] = deck.main.get(n, 0) + q
    return deck


@dataclass
class Diff:
    added: dict[str, int]
    removed: dict[str, int]


def diff(old: dict[str, int], new: dict[str, int]) -> Diff:
    added, removed = {}, {}
    for name in set(old) | set(new):
        d = new.get(name, 0) - old.get(name, 0)
        if d > 0:
            added[name] = d
        elif d < 0:
            removed[name] = -d
    return Diff(dict(sorted(added.items())), dict(sorted(removed.items())))


BASIC_LANDS = {
    "Plains", "Island", "Swamp", "Mountain", "Forest", "Wastes",
    "Snow-Covered Plains", "Snow-Covered Island", "Snow-Covered Swamp",
    "Snow-Covered Mountain", "Snow-Covered Forest",
}


def slugify(name: str) -> str:
    """Slug al estilo EDHREC: 'Lathril, Blade of the Elves' -> 'lathril-blade-of-the-elves'."""
    s = unicodedata.normalize("NFKD", name.split(" // ")[0]).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[’'`,.!?:\"()]", "", s)
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")
