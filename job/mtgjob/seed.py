"""Carga inicial de mazos desde archivos de texto (exportación de Moxfield).

Uso: python -m mtgjob seed ../data/decks/*.txt --principal kwia-vigorbloom
Un mazo que ya existe (mismo slug) recibe una versión nueva solo si su lista cambió.
"""
from __future__ import annotations

import json
from pathlib import Path

from .db import Database
from .decklist import diff, parse, slugify
from .pipeline import now


def import_deck(db: Database, text: str, tier: str = "secundario", note: str | None = None) -> dict:
    deck = parse(text)
    if not deck.commanders:
        raise ValueError("No encontré el comandante: debe ir al final, separado por una línea en blanco.")
    slug = slugify(deck.commanders[0])
    ts = now()
    existing = db.query("SELECT * FROM decks WHERE slug = ?", [slug])
    if existing:
        d = existing[0]
        old_rows = db.query("SELECT name, quantity, section FROM deck_cards WHERE version_id = ?",
                            [d["current_version_id"]])
        old = {r["name"]: r["quantity"] for r in old_rows}
        changes = diff(old, deck.all_cards())
        if not changes.added and not changes.removed:
            return {"slug": slug, "status": "sin cambios"}
        deck_id = d["id"]
    else:
        db.execute("INSERT INTO decks (slug, name, commanders, tier, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                   [slug, " & ".join(deck.commanders), json.dumps(deck.commanders), tier, ts, ts])
        deck_id = db.query("SELECT id FROM decks WHERE slug = ?", [slug])[0]["id"]
        changes = None
    version = db.query("INSERT INTO deck_versions (deck_id, raw_text, note, created_at) VALUES (?,?,?,?) RETURNING id",
                       [deck_id, text, note, ts])[0]["id"]
    rows = [(version, n, q, "main") for n, q in deck.main.items()] + [(version, c, 1, "commander") for c in deck.commanders]
    db.upsert("deck_cards", ["version_id", "name", "quantity", "section"], rows)
    if changes:
        ch = [(deck_id, version, n, "in", q, None, ts) for n, q in changes.added.items()]
        ch += [(deck_id, version, n, "out", q, None, ts) for n, q in changes.removed.items()]
        db.upsert("changes", ["deck_id", "version_id", "card_name", "direction", "quantity", "reason", "created_at"], ch)
    db.execute("UPDATE decks SET current_version_id = ?, updated_at = ? WHERE id = ?", [version, ts, deck_id])
    return {"slug": slug, "status": "actualizado" if changes else "creado", "total": deck.total}


def seed(db: Database, files: list[str], principal: list[str]) -> list[dict]:
    out = []
    for f in files:
        text = Path(f).read_text(encoding="utf-8")
        slug = slugify(parse(text).commanders[0]) if parse(text).commanders else ""
        out.append(import_deck(db, text, tier="principal" if slug in principal else "secundario",
                               note="Carga inicial"))
    return out
