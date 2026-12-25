"""Lotes de la colección cargados desde fotos.

Claude lee las fotos en el chat y deja un archivo `lotes/<nombre>.json` en el repositorio:

    {"user": "jaz", "label": "Lote 1", "photos": 5,
     "items": [{"photo": 1, "raw": "Smothering Tithe", "name": "Smothering Tithe", "quantity": 1},
               {"photo": 2, "raw": "Lifelong Friendship", "name": "Eladamri's Call", "status": "duda",
                "options": ["Eladamri's Call"], "note": "Nombre de Avatar"},
               {"photo": 4, "raw": null, "status": "no", "note": "No se lee el nombre"}]}

Este comando crea el lote como «pendiente» (no toca la colección). La persona lo revisa y lo agrega desde la web.
Trae de Scryfall los datos de las cartas nuevas; un nombre que Scryfall no reconoce queda «por revisar».
"""
from __future__ import annotations

import json
from pathlib import Path

from .decklist import BASIC_LANDS


def import_dir(pipe, folder: str | Path) -> int:
    db, say = pipe.db, pipe.say
    done = {r["source_key"] for r in db.query("SELECT source_key FROM import_batches")}
    users = {r["slug"]: r["id"] for r in db.query("SELECT id, slug FROM users")}
    created = 0
    for f in sorted(Path(folder).glob("*.json")):
        key = f.name
        if key in done:
            continue
        data = json.loads(f.read_text(encoding="utf-8"))
        uid = users.get(data.get("user", "jaz"))
        if not uid:
            say(f"{key}: no existe el perfil «{data.get('user')}»")
            continue
        items = data.get("items", [])
        # Cartas impresas en otro idioma: se busca su nombre de reglas en Scryfall
        for i in items:
            lang = i.get("lang") or data.get("lang")
            if not i.get("name") and i.get("raw") and lang and lang != "en" and i.get("status") != "no":
                found = pipe.src.name_from_printed(i["raw"], lang)
                if found:
                    i["name"] = found
                    i["note"] = (i.get("note") + " · " if i.get("note") else "") + f"Impresa en {lang}"
                else:
                    i["status"], i["note"] = "duda", (i.get("note") + " · " if i.get("note") else "") + f"No encontré «{i['raw']}» en {lang}: escribe el nombre en inglés"
        names = {i["name"] for i in items if i.get("name")} | {o for i in items for o in i.get("options") or []}
        pipe.fetch_missing(names - BASIC_LANDS)
        pipe.price_names(names)
        known = set(pipe.card_rows()) | {r["name"] for r in db.query("SELECT name FROM card_names")} | BASIC_LANDS
        ts = pipe_now()
        row = db.query("INSERT INTO import_batches (user_id, label, source_key, photos, note, created_at) VALUES (?,?,?,?,?,?) RETURNING id",
                       [uid, data.get("label") or f.stem, key, int(data.get("photos") or 0), data.get("note"), ts])
        bid = row[0]["id"]
        rows = []
        for pos, i in enumerate(items, 1):
            name = i.get("name")
            status = i.get("status") or ("ok" if name else "no")
            if not name and status == "duda":
                status = "duda"
            note = i.get("note")
            options = [o for o in i.get("options") or [] if o in known]
            if name and name not in known:
                status, note = "duda", (note + " · " if note else "") + "Scryfall no la reconoce"
            rows.append((bid, pos, i.get("photo"), i.get("raw"), name, status, json.dumps(options, ensure_ascii=False) if options else None,
                         max(0, int(i.get("quantity", 1) if name else 0)), note))
        db.upsert("import_items", ["batch_id", "pos", "photo", "raw", "card_name", "status", "options", "quantity", "note"], rows)
        ok = sum(1 for r in rows if r[5] == "ok")
        say(f"{key}: {data.get('label')} · {len(rows)} cartas ({ok} seguras, {len(rows) - ok} por revisar)")
        created += 1
    return created


def pipe_now() -> str:
    from .pipeline import now
    return now()
