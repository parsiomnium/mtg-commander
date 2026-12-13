"""Cambia el estado de cartas de la lista de compras (y agrega las que no estaban).

Se usa desde el workflow «Estado de compras»: una carta por línea, en inglés o con el nombre impreso en español.
Las que ya están en la lista cambian de estado; las que no, se agregan con ese estado (sin mazo asignado).
"""
from __future__ import annotations

ESTADOS = {"pendiente": "Por comprar", "comprada": "Comprada", "en_camino": "En camino", "llego": "Llegó"}


def set_status(pipe, user: str, estado: str, lines: list[str]) -> list[str]:
    from .lotes import pipe_now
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
            db.execute("UPDATE wishlist SET status = ?, status_at = ?, deck_id = COALESCE(?, deck_id) WHERE user_id = ? AND card_name = ?",
                       [estado, ts, deck_id, uid, real])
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
