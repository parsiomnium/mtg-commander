"""Crea un mazo nuevo en un perfil desde una lista de texto (p. ej. un kit de inicio de 60 cartas).

La primera línea es la carta insignia / comandante. Con 100 cartas el mazo queda como Commander; con menos,
como Standard (kit de 60, la insignia no es comandante de verdad). No toca el inventario.
"""
from __future__ import annotations

import json
import re

from .precon_nuevo import BASICS, slugify


def mazo_nuevo(pipe, user: str, nombre: str, archivo: str) -> list[str]:
    from .lotes import pipe_now
    db = pipe.db
    u = next(iter(db.query("SELECT id, slug FROM users WHERE slug = ? OR lower(name) LIKE ?", [user, f"{user.lower()}%"])), None)
    if not u:
        raise SystemExit(f"No existe el perfil «{user}»")
    uid = u["id"]
    rows: list[tuple[str, int]] = []
    for line in open(archivo, encoding="utf-8"):
        m = re.match(r"\s*(\d+)x?\s+(.+?)\s*$", line)
        if m:
            rows.append((m.group(2), int(m.group(1))))
    if not rows:
        raise SystemExit("La lista está vacía")
    head = rows[0][0]
    main: dict[str, int] = {}
    for n, q in rows[1:]:
        main[n] = main.get(n, 0) + q
    pipe.fetch_missing({n for n in [*main, head] if n not in BASICS})
    known = pipe.card_rows()
    slug = ("" if uid == 1 else f"u{uid}-") + slugify(head)
    # 100 cartas (99 + insignia) = Commander con comandante de verdad; si no, kit de 60 (Standard)
    fmt = "commander" if sum(main.values()) + 1 >= 100 else "standard"
    if db.query("SELECT 1 FROM decks WHERE slug = ?", [slug]):
        db.execute("UPDATE decks SET format = ? WHERE slug = ?", [fmt, slug])
        return [f"Ya existe un mazo con el slug {slug}: solo dejé su formato en {fmt}"]
    ts = pipe_now()
    ident = "".join(c for c in "WUBRG" if c in (known.get(head) or {}).get("color_identity", ""))
    db.execute("INSERT INTO decks (user_id, slug, name, commanders, color_identity, tier, format, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
               [uid, slug, nombre, json.dumps([head]), ident, "secundario", fmt, ts, ts])
    did = db.query("SELECT id FROM decks WHERE slug = ?", [slug])[0]["id"]
    text = "\n".join(f"{q} {n}" for n, q in main.items()) + "\n\n" + f"1 {head}"
    db.execute("INSERT INTO deck_versions (deck_id, raw_text, note, created_at) VALUES (?,?,?,?)", [did, text, f"Lista inicial: {nombre}", ts])
    vid = db.query("SELECT MAX(id) AS id FROM deck_versions WHERE deck_id = ?", [did])[0]["id"]
    for n, q in main.items():
        db.execute("INSERT INTO deck_cards (version_id, name, oracle_id, quantity, section) VALUES (?,?,?,?, 'main')",
                   [vid, n, (known.get(n) or {}).get("oracle_id"), q])
    db.execute("INSERT INTO deck_cards (version_id, name, oracle_id, quantity, section) VALUES (?,?,?,1, 'commander')",
               [vid, head, (known.get(head) or {}).get("oracle_id")])
    db.execute("UPDATE decks SET current_version_id = ? WHERE id = ?", [vid, did])
    db.execute("INSERT INTO settings (key, value) VALUES ('analysis_requested', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", [ts])
    missing = [n for n in [*main, head] if n not in BASICS and n not in known]
    out = [f"Mazo creado: {nombre} (perfil {u['slug']}, id {did}), {sum(main.values()) + 1} cartas. Análisis pedido."]
    if missing:
        out.append("Cartas sin datos de Scryfall: " + ", ".join(missing))
    return out
