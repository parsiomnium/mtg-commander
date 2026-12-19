"""Agrega o saca cartas de un mazo, igual que la web (nueva versión, registro de cambios e inventario).

Se usa desde el workflow «Editar mazo» cuando Jaz pide un cambio por chat. Mismo efecto que
`editDeckCards` + `saveDeckVersion` de la web: la versión nueva queda como actual, los cambios
quedan en `changes` (entra/sale) y las copias libres se ajustan.
"""
from __future__ import annotations

BASICS = {"Plains", "Island", "Swamp", "Mountain", "Forest", "Wastes"}


def edit_deck(pipe, user: str, deck_prefix: str, add: list[str], remove: list[str], note: str, replace: bool = False) -> list[str]:
    from .lotes import pipe_now
    db = pipe.db
    uid = next((r["id"] for r in db.query("SELECT id FROM users WHERE slug = ?", [user])), None)
    if not uid:
        raise SystemExit(f"No existe el perfil «{user}»")
    decks = [r for r in db.query("SELECT id, name, current_version_id FROM decks WHERE user_id = ?", [uid])
             if r["name"].lower().startswith(deck_prefix.lower())]
    if len(decks) != 1:
        raise SystemExit(f"«{deck_prefix}» no identifica un solo mazo ({len(decks)} coinciden)")
    deck = decks[0]
    rows = db.query("SELECT name, quantity, section FROM deck_cards WHERE version_id = ?", [deck["current_version_id"]])
    main: dict[str, int] = {}
    commanders: list[str] = []
    for r in rows:
        if r["section"] == "commander":
            commanders.append(r["name"])
        else:
            main[r["name"]] = main.get(r["name"], 0) + int(r["quantity"])
    known = {n.lower(): n for n in pipe.card_rows()}

    cache: dict[str, str | None] = {}

    def real(raw: str) -> str | None:
        if raw in cache:
            return cache[raw]
        if raw in BASICS:  # las básicas no están en la tabla de cartas
            return raw
        n = known.get(raw.lower())  # nombre en inglés ya conocido: sin consultar Scryfall
        if not n:
            name = pipe.src.name_from_printed(raw, "es") or raw
            n = known.get(name.lower())
            if not n:
                pipe.fetch_missing({name})
                known.update({x.lower(): x for x in pipe.card_rows()})
                n = known.get(name.lower())
        cache[raw] = n
        return n

    out: list[str] = []
    if replace:  # la lista nueva reemplaza todo el mazo (menos el comandante): sale lo que no viene
        keep: dict[str, int] = {}
        for raw in add:
            n = real(raw)
            if n:
                keep[n] = keep.get(n, 0) + 1
        remove = []
        for n, q in main.items():
            extra = q - (keep.get(n, 0) if n in BASICS else min(1, keep.get(n, 0)))
            remove += [n] * max(0, extra)
        add = [raw for raw in add if (real(raw) or raw) not in main or (real(raw) in BASICS)]
        for n in BASICS:  # básicas: solo la diferencia
            have = main.get(n, 0)
            want = keep.get(n, 0)
            add = [a for a in add if real(a) != n] + [n] * max(0, want - have)
    added: dict[str, int] = {}
    removed: dict[str, int] = {}
    for raw in remove:
        n = real(raw) or raw
        if n not in main:
            out.append(f"✗ {raw}: no está en el mazo")
            continue
        main[n] -= 1
        if not main[n]:
            del main[n]
        removed[n] = removed.get(n, 0) + 1
        out.append(f"− sale {n}")
    for raw in add:
        n = real(raw)
        if not n:
            out.append(f"✗ {raw}: no la encontré")
            continue
        if n in main and n not in BASICS:
            out.append(f"= {n}: ya estaba en el mazo")
            continue
        main[n] = main.get(n, 0) + 1
        added[n] = added.get(n, 0) + 1
        out.append(f"+ entra {n}")
    if not added and not removed:
        return out + ["Sin cambios"]

    ts = pipe_now()
    text = "\n".join(f"{q} {n}" for n, q in main.items()) + "\n\n" + "\n".join(f"1 {c}" for c in commanders)
    db.execute("INSERT INTO deck_versions (deck_id, raw_text, note, created_at) VALUES (?,?,?,?)", [deck["id"], text, note, ts])
    vid = db.query("SELECT MAX(id) AS id FROM deck_versions WHERE deck_id = ?", [deck["id"]])[0]["id"]
    names = list(main) + commanders
    oid: dict[str, str] = {}
    for i in range(0, len(names), 90):  # D1: máximo 100 parámetros por consulta
        part = names[i:i + 90]
        oid.update({r["name"]: r["oracle_id"] for r in db.query(
            f"SELECT name, oracle_id FROM cards WHERE name IN ({','.join('?' * len(part))})", part)})
    for n, q in main.items():
        db.execute("INSERT INTO deck_cards (version_id, name, oracle_id, quantity, section) VALUES (?,?,?,?, 'main')",
                   [vid, n, oid.get(n), q])
    for c in commanders:
        db.execute("INSERT INTO deck_cards (version_id, name, oracle_id, quantity, section) VALUES (?,?,?,1, 'commander')",
                   [vid, c, oid.get(c)])
    for n, q in added.items():
        db.execute("INSERT INTO changes (deck_id, version_id, card_name, direction, quantity, reason, created_at) VALUES (?,?,?,'in',?,?,?)",
                   [deck["id"], vid, n, q, note, ts])
        if n not in BASICS:
            db.execute("UPDATE inventory SET free_qty = MAX(0, free_qty - ?), updated_at = ? WHERE user_id = ? AND card_name = ? AND free_qty > 0",
                       [q, ts, 1, n])  # colección compartida: siempre la persona 1
    for n, q in removed.items():
        db.execute("INSERT INTO changes (deck_id, version_id, card_name, direction, quantity, reason, created_at) VALUES (?,?,?,'out',?,?,?)",
                   [deck["id"], vid, n, q, note, ts])
        if n not in BASICS:
            db.execute("INSERT INTO inventory (user_id, card_name, free_qty, known, source, updated_at) VALUES (?,?,?,1,'salida',?) "
                       "ON CONFLICT(user_id, card_name) DO UPDATE SET free_qty = inventory.free_qty + excluded.free_qty, known = 1, updated_at = excluded.updated_at",
                       [1, n, q, ts])
    db.execute("UPDATE decks SET current_version_id = ?, updated_at = ? WHERE id = ?", [vid, ts, deck["id"]])
    db.execute("INSERT INTO settings (key, value) VALUES ('analysis_requested', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", [ts])
    total = sum(main.values()) + len(commanders)
    return out + [f"{deck['name']}: versión {vid}, {total} cartas. Análisis pedido."]
