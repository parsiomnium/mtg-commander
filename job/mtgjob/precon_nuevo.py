"""Crea un mazo nuevo en un perfil a partir de un precon oficial de MTGJSON (comandante + 99).

Se usa desde el workflow «Cargar precon». Deja el mazo con su precon marcado (`decks.precon`), nivel
Secundario, y pide análisis. No toca el inventario: las cartas del precon vienen con el mazo.
"""
from __future__ import annotations

import json
import re
import unicodedata

BASICS = {"Plains", "Island", "Swamp", "Mountain", "Forest", "Wastes"}


def slugify(name: str) -> str:
    s = unicodedata.normalize("NFKD", name.split(" // ")[0]).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[’'`,.!?:\"()]", "", s)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def precon_nuevo(pipe, user: str, query: str, file: str | None = None) -> list[str]:
    from .lotes import pipe_now
    db = pipe.db
    u = next(iter(db.query("SELECT id, slug FROM users WHERE slug = ? OR lower(name) LIKE ?", [user, f"{user.lower()}%"])), None)
    if not u:
        raise SystemExit(f"No existe el perfil «{user}»")
    uid = u["id"]
    if not file:
        res = pipe.src.mtgjson("DeckList.json") or {}
        q = query.lower()
        found = [d for d in res.get("data", []) if d.get("type") == "Commander Deck" and d.get("fileName") and q in d["name"].lower()]
        if not found:
            otros = [d for d in res.get("data", []) if d.get("fileName") and q in d["name"].lower()]
            raise SystemExit(f"No hay precon Commander que se llame «{query}». Otros mazos con ese nombre:\n" + "\n".join(
                f"  {d['fileName']}  ({d['name']}, {d.get('type')}, {d.get('releaseDate')})" for d in otros))
        if len(found) > 1:
            raise SystemExit("Hay varios precons, indica el archivo:\n" + "\n".join(f"  {d['fileName']}  ({d['name']}, {d.get('releaseDate')})" for d in found))
        file = found[0]["fileName"]
    data = ((pipe.src.mtgjson(f"decks/{file}.json") or {}).get("data")) or {}
    if not data:
        raise SystemExit(f"No pude bajar el precon {file}")
    commanders = [c["name"] for c in data.get("commander", [])]
    if not commanders:
        raise SystemExit("El precon no trae comandante")
    main: dict[str, int] = {}
    for c in data.get("mainBoard", []):
        n = c["name"].split(" // ")[0] if c.get("layout") in ("transform", "modal_dfc", "flip", "meld") else c["name"]
        main[n] = main.get(n, 0) + int(c.get("count") or 1)
    pipe.fetch_missing({n for n in [*main, *commanders] if n not in BASICS})
    known = pipe.card_rows()
    slug = ("" if uid == 1 else f"u{uid}-") + slugify(commanders[0])
    if db.query("SELECT 1 FROM decks WHERE slug = ?", [slug]):
        return [f"Ya existe un mazo con el comandante {commanders[0]} (slug {slug}): no hice nada"]
    ts = pipe_now()
    ident = "".join(c for c in "WUBRG" if any(c in (known.get(n) or {}).get("color_identity", "") for n in commanders))
    db.execute("INSERT INTO decks (user_id, slug, name, commanders, color_identity, tier, precon, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
               [uid, slug, " & ".join(commanders), json.dumps(commanders), ident, "secundario", file, ts, ts])
    did = db.query("SELECT id FROM decks WHERE slug = ?", [slug])[0]["id"]
    text = "\n".join(f"{q} {n}" for n, q in main.items()) + "\n\n" + "\n".join(f"1 {c}" for c in commanders)
    db.execute("INSERT INTO deck_versions (deck_id, raw_text, note, created_at) VALUES (?,?,?,?)", [did, text, f"Precon oficial {data.get('name', file)}", ts])
    vid = db.query("SELECT MAX(id) AS id FROM deck_versions WHERE deck_id = ?", [did])[0]["id"]
    for n, q in main.items():
        db.execute("INSERT INTO deck_cards (version_id, name, oracle_id, quantity, section) VALUES (?,?,?,?, 'main')",
                   [vid, n, (known.get(n) or {}).get("oracle_id"), q])
    for c in commanders:
        db.execute("INSERT INTO deck_cards (version_id, name, oracle_id, quantity, section) VALUES (?,?,?,1, 'commander')",
                   [vid, c, (known.get(c) or {}).get("oracle_id")])
    db.execute("UPDATE decks SET current_version_id = ? WHERE id = ?", [vid, did])
    db.execute("INSERT INTO settings (key, value) VALUES ('analysis_requested', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", [ts])
    missing = [n for n in [*main, *commanders] if n not in BASICS and n not in known]
    out = [f"Mazo creado: {' & '.join(commanders)} (perfil {u['slug']}, id {did}), {sum(main.values()) + len(commanders)} cartas, precon {file}. Análisis pedido."]
    if missing:
        out.append("Cartas sin datos de Scryfall: " + ", ".join(missing))
    return out
