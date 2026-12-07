"""Fichas (tokens), emblemas y demás objetos que crean las cartas de cada mazo, en formato para pegar en Moxfield.

Usa all_parts de Scryfall (component = "token"). Escribe:
  tokens/todas.txt           una línea por ficha distinta, para toda la colección
  tokens/<mazo>.txt          lo mismo por mazo
  tokens/detalle.md          qué carta crea cada ficha, por mazo
"""
from __future__ import annotations

from pathlib import Path

from .decklist import BASIC_LANDS, slugify
from .http import request_json
from .sources import scryfall


def _line(t: dict) -> str:
    return f"1 {t['name']} ({t['set'].upper()}) {t['collector_number']}"


def _desc(t: dict) -> str:
    pt = f" {t['power']}/{t['toughness']}" if t.get("power") is not None else ""
    colors = "".join(t.get("colors") or []) or "incolora"
    return f"{t['type_line']}{pt} · {colors}"


def build(decks: list[dict], out_dir: Path) -> dict:
    names = sorted({n for d in decks for n in list(d["main"]) + d["commander_list"] if n not in BASIC_LANDS})
    cards, missing = scryfall.fetch_cards(names)
    by_name = {(c.get("_asked_as") or c["name"]): c for c in cards}
    # Partes «token» de cada carta (incluye emblemas, mazmorras y similares)
    makes: dict[str, list[str]] = {}
    ids: set[str] = set()
    for name, c in by_name.items():
        for p in c.get("all_parts") or []:
            if p.get("component") == "token" and p.get("id") != c.get("id"):
                makes.setdefault(name, []).append(p["id"])
                ids.add(p["id"])
    tokens: dict[str, dict] = {}
    idl = sorted(ids)
    for i in range(0, len(idl), 75):
        res = request_json(f"{scryfall.API}/cards/collection", method="POST",
                           body={"identifiers": [{"id": x} for x in idl[i:i + 75]]}, min_interval=0.6)
        for t in res.get("data", []):
            tokens[t["id"]] = t
    # Misma ficha en distintas impresiones: se agrupa por oracle_id (o nombre + texto)
    def key(t: dict) -> str:
        return t.get("oracle_id") or f"{t['name']}|{t.get('oracle_text', '')}|{t.get('power')}/{t.get('toughness')}"

    out_dir.mkdir(parents=True, exist_ok=True)
    everything: dict[str, dict] = {}
    detail = ["# Fichas por mazo\n"]
    summary = {}
    for d in decks:
        per: dict[str, dict] = {}
        who: dict[str, list[str]] = {}
        for n in list(d["commander_list"]) + sorted(d["main"]):
            for tid in makes.get(n, []):
                t = tokens.get(tid)
                if not t:
                    continue
                k = key(t)
                per.setdefault(k, t)
                everything.setdefault(k, t)
                if n not in who.setdefault(k, []):
                    who[k].append(n)
        lines = sorted({_line(t) for t in per.values()})
        (out_dir / f"{slugify(d['name'])}.txt").write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        detail.append(f"\n## {d['name']} ({len(per)})\n")
        for k, t in sorted(per.items(), key=lambda kv: kv[1]["name"]):
            detail.append(f"- **{t['name']}** — {_desc(t)} — `{_line(t)}` — la crean: {', '.join(who[k])}")
        summary[d["name"]] = len(per)
    all_lines = sorted({_line(t) for t in everything.values()})
    (out_dir / "todas.txt").write_text("\n".join(all_lines) + "\n", encoding="utf-8")
    if missing:
        detail.append("\n## Cartas no encontradas en Scryfall\n\n" + ", ".join(missing))
    (out_dir / "detalle.md").write_text("\n".join(detail) + "\n", encoding="utf-8")
    return {"total": len(everything), "por_mazo": summary, "no_encontradas": missing}
