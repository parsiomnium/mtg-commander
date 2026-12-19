"""Cambia el estado de cartas de la lista de compras (y agrega las que no estaban).

Se usa desde el workflow «Estado de compras»: una carta por línea, en inglés o con el nombre impreso en español.
Las que ya están en la lista cambian de estado; las que no, se agregan con ese estado (sin mazo asignado).
"""
from __future__ import annotations

ESTADOS = {"pendiente": "Por comprar", "comprada": "Comprada", "en_camino": "En camino", "llego": "Llegó"}


def collect(pipe, uid: int, lines: list[str]) -> list[str]:
    """Suma a la colección (1 copia libre) las cartas marcadas «Llegó» que aún no se sumaron. Igual que el botón de la web."""
    from .lotes import pipe_now
    db, out, ts = pipe.db, [], pipe_now()
    for raw in (l.strip() for l in lines if l.strip()):
        name = pipe.src.name_from_printed(raw, "es") or raw
        w = db.query("SELECT card_name, status, collected_at FROM wishlist WHERE user_id = ? AND lower(card_name) = lower(?)", [uid, name])
        if not w:
            out.append(f"✗ {raw}: no está en la lista de compras")
            continue
        w = w[0]
        if w["status"] != "llego" or w["collected_at"]:
            out.append(f"= {w['card_name']}: " + ("ya estaba en la colección" if w["collected_at"] else "no está marcada «Llegó»"))
            continue
        n = w["card_name"]
        db.execute("INSERT INTO inventory (user_id, card_name, free_qty, known, source, updated_at) VALUES (?,?,1,1,'importacion',?) "
                   "ON CONFLICT(user_id, card_name) DO UPDATE SET free_qty = inventory.free_qty + 1, known = 1, updated_at = excluded.updated_at", [uid, n, ts])
        db.execute("INSERT INTO collection_log (user_id, kind, card_name, delta, note, created_at) VALUES (?, 'manual', ?, 1, 'Llegó de compras', ?)", [uid, n, ts])
        db.execute("UPDATE wishlist SET collected_at = ? WHERE user_id = ? AND card_name = ?", [ts, uid, n])
        out.append(f"✓ {n}: sumada a la colección")
    db.execute("INSERT INTO settings (key, value) VALUES ('analysis_requested', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", [ts])
    return out


def set_status(pipe, user: str, estado: str, lines: list[str]) -> list[str]:
    user = "jaz"  # compras y colección son compartidas: siempre la persona 1
    from .lotes import pipe_now
    if estado == "ya_en_coleccion":  # llegaron y ya se sumaron por otro lado (lote): solo esconde el botón
        uid = next((r["id"] for r in pipe.db.query("SELECT id FROM users WHERE slug = ?", [user])), None)
        ts, out = pipe_now(), []
        for raw in (l.strip() for l in lines if l.strip()):
            pipe.db.execute("UPDATE wishlist SET collected_at = ? WHERE user_id = ? AND lower(card_name) = lower(?) AND status = 'llego'", [ts, uid, raw])
            out.append(f"✓ {raw}: marcada como ya en la colección")
        return out
    if estado == "coleccion":
        uid = next((r["id"] for r in pipe.db.query("SELECT id FROM users WHERE slug = ?", [user])), None)
        return collect(pipe, uid, lines)
    if estado not in ESTADOS:
        raise SystemExit(f"Estado no válido: {estado} (usa {', '.join(ESTADOS)})")
    db = pipe.db
    uid = next((r["id"] for r in db.query("SELECT id FROM users WHERE slug = ?", [user])), None)
    if not uid:
        raise SystemExit(f"No existe el perfil «{user}»")
    have = {r["card_name"].lower(): r["card_name"] for r in db.query("SELECT card_name FROM wishlist WHERE user_id = ?", [uid])}
    out: list[str] = []
    ts = pipe_now()
    decks = {r["slug"]: r["id"] for r in db.query("SELECT id, slug FROM decks WHERE user_id = ?", [uid])}
    for line in (l.strip() for l in lines):
        if not line:
            continue
        raw, _, mazo = (p.strip() for p in line.partition("@"))  # «Carta @ mazo»: además asigna el mazo (inicio del slug)
        deck_id = None
        if mazo:
            hits = [i for sl, i in decks.items() if sl.startswith(mazo.lower())]
            if len(hits) != 1:
                out.append(f"✗ «{raw}»: mazo «{mazo}» no válido")
                continue
            deck_id = hits[0]
        name = pipe.src.name_from_printed(raw, "es") or raw  # español → nombre de reglas; si no, ya viene en inglés
        key = name.lower()
        if key in have:
            real = have[key]
            db.execute("UPDATE wishlist SET status = ?, status_at = ?, deck_id = COALESCE(?, deck_id), "
                       "collected_at = CASE WHEN ? = 'llego' THEN collected_at ELSE NULL END WHERE user_id = ? AND card_name = ?",
                       [estado, ts, deck_id, estado, uid, real])
            out.append(f"✓ {real}: {ESTADOS[estado]}" + ("" if real == raw else f"  (de «{raw}»)"))
            continue
        pipe.fetch_missing({name})
        known = {n.lower(): n for n in pipe.card_rows()}
        if key not in known:
            out.append(f"✗ «{raw}»: no la encontré (escríbela en inglés)")
            continue
        real = known[key]
        db.execute("INSERT INTO wishlist (user_id, card_name, deck_id, note, created_at, base_usd, status, status_at) "
                   "VALUES (?,?,?,?,?,(SELECT usd FROM prices WHERE card_name = ?),?,?)",
                   [uid, real, deck_id, "Compra ya hecha", ts, real, estado, ts])
        out.append(f"+ {real}: agregada como {ESTADOS[estado]} (no estaba en la lista)" + ("" if real == raw else f"  (de «{raw}»)"))
    return out
