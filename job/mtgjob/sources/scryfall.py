"""Scryfall: datos de cartas y etiquetas de función (Tagger).

Documentación: https://scryfall.com/docs/api — exige User-Agent y Accept propios
y pide menos de 10 llamadas por segundo (ver http.py).
"""
from __future__ import annotations

from ..gamechangers import is_gc

import urllib.parse

from ..http import request_json

API = "https://api.scryfall.com"
WUBRG = "WUBRG"


def _order(colors) -> str:
    return "".join(c for c in WUBRG if c in (colors or []))


def fetch_cards(names: list[str]) -> tuple[list[dict], list[str]]:
    """Datos de cartas por nombre exacto, 75 por llamada (/cards/collection)."""
    found, missing = [], []
    unique = list(dict.fromkeys(names))
    for i in range(0, len(unique), 75):
        chunk = unique[i:i + 75]
        res = request_json(f"{API}/cards/collection", method="POST",
                           body={"identifiers": [{"name": n} for n in chunk]}, min_interval=0.6)
        found.extend(res.get("data", []))
        for nf in res.get("not_found", []):
            missing.append(nf.get("name", "?"))
    # Cartas partidas o de dos caras: reintenta con el nombre de la primera cara.
    retry = {n.split(" // ")[0]: n for n in missing if " // " in n}
    if retry:
        res = request_json(f"{API}/cards/collection", method="POST",
                           body={"identifiers": [{"name": n} for n in retry]}, min_interval=0.6)
        for card in res.get("data", []):
            card["_asked_as"] = retry.get(card["name"].split(" // ")[0])
            found.append(card)
        got = {retry.get(c["name"].split(" // ")[0]) for c in res.get("data", [])}
        missing = [n for n in missing if n not in got]
    return found, missing


def normalize(raw: dict) -> dict:
    faces = raw.get("card_faces") or []
    front = faces[0] if faces else raw
    oracle_id = raw.get("oracle_id") or front.get("oracle_id")
    mana_cost = raw.get("mana_cost")
    if mana_cost is None and faces:
        mana_cost = " // ".join(f.get("mana_cost", "") for f in faces)
    image = (raw.get("image_uris") or front.get("image_uris") or {}).get("normal")
    front_type = front.get("type_line", raw.get("type_line", ""))
    produced = raw.get("produced_mana") or []
    aliases = []
    if " // " in raw["name"]:
        aliases.append(raw["name"].split(" // ")[0])
        aliases.append(raw["name"].replace(" // ", "/"))
    if raw.get("_asked_as") and raw["_asked_as"] != raw["name"]:
        aliases.append(raw["_asked_as"])
    text = raw.get("oracle_text")
    if text is None and faces:
        text = "\n—\n".join(f.get("oracle_text", "") for f in faces)
    return {
        "oracle_text": text or "",
        "oracle_id": oracle_id,
        "name": raw["name"],
        "mana_cost": mana_cost or "",
        "cmc": float(raw.get("cmc") or 0),
        "type_line": raw.get("type_line", ""),
        "color_identity": _order(raw.get("color_identity")),
        "produced_mana": _order(produced),
        "is_land": 1 if "Land" in front_type.split("—")[0] else 0,
        "game_changer": 1 if is_gc(raw.get("name", ""), raw.get("game_changer")) else 0,
        "legal_commander": 1 if (raw.get("legalities") or {}).get("commander") in ("legal", "restricted") else 0,
        "image_url": image,
        "scryfall_uri": raw.get("scryfall_uri"),
        "usd": _price(raw),
        "power": raw.get("power", front.get("power")),
        "toughness": raw.get("toughness", front.get("toughness")),
        "aliases": aliases,
    }


def _price(raw: dict):
    pr = raw.get("prices") or {}
    for k in ("usd", "usd_foil", "usd_etched"):  # respaldo: carta que solo existe foil también tiene precio
        try:
            if pr.get(k):
                return float(pr[k])
        except ValueError:
            continue
    return None


def tag_members(tag: str) -> set[str]:
    """Nombres de todas las cartas legales en Commander con la etiqueta `otag:<tag>`."""
    return search_names(f"otag:{tag} legal:commander")


def search_names(query: str) -> set[str]:
    q = urllib.parse.quote(query)
    url = f"{API}/cards/search?q={q}&unique=cards&order=name"
    names: set[str] = set()
    while url:
        res = request_json(url, min_interval=0.6)  # Scryfall limita más las búsquedas
        if res is None:  # 404 = búsqueda sin resultados
            break
        names.update(c["name"] for c in res.get("data", []))
        url = res.get("next_page") if res.get("has_more") else None
    return names


BASICS = ["Plains", "Island", "Swamp", "Mountain", "Forest", "Wastes"]


def card_set(name: str) -> str | None:
    """Edición de la impresión por defecto de una carta (la del comandante decide el arte de las tierras)."""
    res = request_json(f"{API}/cards/named?exact={urllib.parse.quote(name)}", min_interval=0.2)
    return (res or {}).get("set")


def _basic_prints(query: str) -> dict[str, dict]:
    url = f"{API}/cards/search?q={urllib.parse.quote(query)}&unique=prints&order=released&dir=desc"
    out: dict[str, dict] = {}
    pages = 0
    while url and pages < 3:
        res = request_json(url, min_interval=0.6)
        if res is None:
            break
        for c in res.get("data", []):
            img = (c.get("image_uris") or {}).get("normal")
            if c.get("name") in BASICS and c["name"] not in out and img:
                out[c["name"]] = {"image": img, "set": c.get("set"), "set_name": c.get("set_name")}
        if len(out) == len(BASICS):
            break
        url = res.get("next_page") if res.get("has_more") else None
        pages += 1
    return out


def fullart_basics(set_code: str | None) -> dict[str, dict]:
    """Tierras básicas de arte completo: de la edición del comandante y, si falta alguna, la más reciente que exista."""
    found = _basic_prints(f"t:basic is:fullart set:{set_code}") if set_code else {}
    if len(found) < 5:
        for k, v in _basic_prints("t:basic is:fullart lang:en").items():
            found.setdefault(k, v)
    return found


def name_from_printed(printed: str, lang: str = "es") -> str | None:
    """Nombre de reglas (inglés) desde el nombre impreso en otro idioma: «Crítica fulminante» → Terminal Criticism."""
    for q in (f'!"{printed}" lang:{lang}', f'"{printed}" lang:{lang}'):
        res = request_json(f"{API}/cards/search?" + urllib.parse.urlencode({"q": q, "include_multilingual": "true", "unique": "cards"}),
                           min_interval=0.15)
        data = (res or {}).get("data") or []
        names = {d.get("name") for d in data if d.get("name")}
        if len(names) == 1:
            return names.pop()
    return None
