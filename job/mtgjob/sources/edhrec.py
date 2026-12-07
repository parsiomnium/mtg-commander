"""EDHREC: estadísticas por comandante.

EDHREC no documenta oficialmente estos JSON; por eso el parseo es defensivo y el
job sigue funcionando (con lo último guardado) si el formato cambia.
"""
from __future__ import annotations

import re

from ..http import request_json

BASE = "https://json.edhrec.com/pages"
_LINE = re.compile(r"^\s*(\d+)\s+(.+?)\s*$")


def _walk(node, key):
    """Encuentra todas las listas bajo `key` en cualquier nivel."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == key:
                yield v
            yield from _walk(v, key)
    elif isinstance(node, list):
        for v in node:
            yield from _walk(v, key)


def parse_commander_page(data: dict) -> dict:
    cards: dict[str, dict] = {}
    new: set[str] = set()
    for cardlists in _walk(data, "cardlists"):
        for cl in cardlists or []:
            is_new = cl.get("tag") == "newcards"
            for cv in cl.get("cardviews", []) or []:
                name = cv.get("name")
                if not name:
                    continue
                if is_new:
                    new.add(name)
                num = int(cv.get("num_decks") or cv.get("inclusion") or 0)
                pot = int(cv.get("potential_decks") or 0)
                inclusion = 100.0 * num / pot if pot else 0.0
                syn = float(cv.get("synergy") or 0)
                # EDHREC entrega la sinergia como fracción (0.45 = +45 %).
                synergy = syn * 100 if -1.5 <= syn <= 1.5 else syn
                cards[name] = {"name": name, "inclusion": round(inclusion, 2), "synergy": round(synergy, 2),
                               "num_decks": num, "potential_decks": pot}
    num_decks = 0
    for v in _walk(data, "num_decks_avg"):
        if isinstance(v, (int, float)):
            num_decks = max(num_decks, int(v))
    if not num_decks:
        num_decks = max((c["potential_decks"] for c in cards.values()), default=0)
    for c in cards.values():
        c["is_new"] = c["name"] in new
    return {"num_decks": num_decks, "cards": list(cards.values()), "themes": parse_themes(data)}


def parse_themes(data: dict) -> list[dict]:
    """Estrategias del comandante (panels.taglinks): [{theme, name, num_decks}], de más a menos mazos."""
    out: dict[str, dict] = {}
    for links in _walk(data, "taglinks"):
        for t in links or []:
            if isinstance(t, dict) and t.get("slug") and t.get("value"):
                out[t["slug"]] = {"theme": t["slug"], "name": t["value"], "num_decks": int(t.get("count") or 0)}
    return sorted(out.values(), key=lambda t: -t["num_decks"])


def parse_average_deck(data: dict) -> dict[str, int]:
    deck: dict[str, int] = {}
    # Formato actual: {"deck": {"cards": {"Creature": [["Nombre", 1], ...], ...}}}
    for node in _walk(data, "deck"):
        if isinstance(node, dict) and isinstance(node.get("cards"), dict):
            for entries in node["cards"].values():
                for e in entries or []:
                    if isinstance(e, list) and e and isinstance(e[0], str):
                        qty = int(e[1]) if len(e) > 1 and isinstance(e[1], (int, float)) else 1
                        deck[e[0]] = deck.get(e[0], 0) + qty
            if deck:
                return deck
    # Formato antiguo: {"deck": ["1 Nombre", ...]}
    for lines in _walk(data, "deck"):
        if isinstance(lines, list) and lines and isinstance(lines[0], str):
            for line in lines:
                m = _LINE.match(line)
                if m:
                    deck[m.group(2)] = deck.get(m.group(2), 0) + int(m.group(1))
            if deck:
                return deck
    return deck


def fetch_commander(slug: str) -> dict | None:
    data = request_json(f"{BASE}/commanders/{slug}.json", min_interval=1.0)
    return parse_commander_page(data) if data else None


def fetch_theme(slug: str, theme: str) -> dict | None:
    data = request_json(f"{BASE}/commanders/{slug}/{theme}.json", min_interval=1.0)
    return parse_commander_page(data) if data else None


def fetch_average_deck(slug: str, theme: str | None = None) -> dict[str, int]:
    path = f"{slug}/{theme}" if theme else slug
    data = request_json(f"{BASE}/average-decks/{path}.json", min_interval=1.0)
    return parse_average_deck(data) if data else {}


def parse_salt(data: dict) -> tuple[dict[str, float], bool]:
    """Página de top/salt: {carta: sal} y si hay más páginas."""
    out: dict[str, float] = {}
    more = bool(next(iter(_walk(data, "more")), None))
    for cardlists in _walk(data, "cardlists"):
        for cl in cardlists or []:
            # La paginación viene dentro de cada lista: cardlists[0].more = "top/salt--1.json"
            more = more or bool(cl.get("more"))
            for cv in cl.get("cardviews", []) or []:
                if cv.get("name") and isinstance(cv.get("salt"), (int, float)):
                    out[cv["name"]] = round(float(cv["salt"]), 3)
    # Las páginas siguientes (top/salt--N.json) traen cardviews y more en la raíz, sin cardlists.
    for cv in data.get("cardviews", []) or []:
        if cv.get("name") and isinstance(cv.get("salt"), (int, float)):
            out[cv["name"]] = round(float(cv["salt"]), 3)
    more = more or bool(data.get("more"))
    return out, more


def fetch_salt(max_pages: int = 20, min_salt: float = 0.5) -> dict[str, float]:
    """Cartas con sal desde la más salada; se detiene cuando la sal baja de min_salt."""
    out: dict[str, float] = {}
    for page in range(max_pages):
        name = "salt" if page == 0 else f"salt--{page}"
        data = request_json(f"{BASE}/top/{name}.json", min_interval=1.0)
        if not data:
            break
        got, more = parse_salt(data)
        out.update(got)
        if not got or not more or min(got.values()) < min_salt:
            break
    return out
