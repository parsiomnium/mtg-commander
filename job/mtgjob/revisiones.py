"""Revisiones de Claude: carga en la web los archivos revisiones/*.json.

Claude revisa un mazo (con tools/contexto.py) y deja un archivo:

    {"deck": 2, "summary": "Una línea con el estado del mazo",
     "replaces": "mazo-2-20261219.json",                       # opcional: borra esa revisión
     "questions": [{"q": "¿Cómo gana más seguido?", "options": ["Combate", "Drenaje", "Las dos"]}],
     "items": [{"kind": "cambio", "in": "Carta A", "out": "Carta B", "src": "libre", "short": "≤8 palabras", "reason": "por qué"},
               {"kind": "nota", "in": "Carta que se queda", "short": "por qué se queda"},
               {"kind": "sale", "out": "Carta C", "reason": "..."},
               {"kind": "entra", "in": "Carta D", "src": "compra", "reason": "..."},
               {"kind": "nota", "reason": "algo que no es un cambio"}]}

Cada punto puede llevar "area": ramp | robo | removal | wipes | proteccion | tutores | counters | mana | tierras
(qué arregla; la web lo muestra también en Funciones y en Base de maná).
Ampliar una revisión ya publicada sin perder lo respondido: {"extends": "mazo-2-….json", "set_area": {"Carta": "robo"},
"items": [...]} agrega puntos y pone áreas a los existentes (por carta que entra o sale).

Cada archivo se carga una sola vez. Marca como atendidos los pedidos de revisión pendientes del mazo.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

KINDS = {"cambio", "sale", "entra", "nota"}


def import_dir(pipe, folder: str | Path) -> int:
    db, say = pipe.db, pipe.say
    # Una revisión que quedó sin puntos (falló a medias) se vuelve a cargar
    for r in db.query("SELECT id FROM reviews r WHERE NOT EXISTS (SELECT 1 FROM review_items i WHERE i.review_id = r.id)"):
        db.execute("DELETE FROM reviews WHERE id = ?", [r["id"]])
    done = {r["source_key"] for r in db.query("SELECT source_key FROM reviews")} | {r["source_key"] for r in db.query("SELECT source_key FROM review_files")}
    n = 0
    for f in sorted(Path(folder).glob("*.json")):
        if f.name in done:
            continue
        data = json.loads(f.read_text(encoding="utf-8"))
        if data.get("extends"):
            base = db.query("SELECT id, deck_id FROM reviews WHERE source_key = ?", [data["extends"]])
            if not base:
                say(f"{f.name}: no existe la revisión {data['extends']}")
                continue
            rid = base[0]["id"]
            for r in data.get("remove_items") or []:   # quitar puntos pendientes que ya no aplican
                db.execute("DELETE FROM review_items WHERE review_id = ? AND status = 'pendiente' AND COALESCE(card_in,'') = ? AND COALESCE(card_out,'') = ?",
                           [rid, r.get("in") or "", r.get("out") or ""])
            for card, area in (data.get("set_area") or {}).items():
                db.execute("UPDATE review_items SET area = ? WHERE review_id = ? AND (card_in = ? OR card_out = ?)", [area, rid, card, card])
            start = db.query("SELECT COALESCE(MAX(pos), 0) AS p FROM review_items WHERE review_id = ?", [rid])[0]["p"]
            items = [i for i in data.get("items", []) if i.get("kind") in KINDS]
            if items:
                pipe.fetch_missing({i["in"] for i in items if i.get("in")})
            for pos, i in enumerate(items, start + 1):
                db.execute("INSERT INTO review_items (review_id, pos, kind, card_in, card_out, src, short, reason, area) VALUES (?,?,?,?,?,?,?,?,?)",
                           [rid, pos, i["kind"], i.get("in"), i.get("out"), i.get("src"), i.get("short"), i.get("reason", ""), i.get("area")])
            if data.get("summary"):
                db.execute("UPDATE reviews SET summary = ? WHERE id = ?", [data["summary"], rid])
            # la ampliación revisa el mazo como está ahora: deja de mostrarse «el mazo cambió después»
            db.execute("UPDATE reviews SET version_id = (SELECT current_version_id FROM decks WHERE id = ?) WHERE id = ?", [base[0]["deck_id"], rid])
            db.execute("INSERT INTO review_files (source_key, created_at) VALUES (?, ?)", [f.name, datetime.now(timezone.utc).isoformat(timespec="seconds")])
            say(f"Revisión ampliada: {data['extends']} · {len(items)} puntos nuevos")
            n += 1
            continue
        deck = db.query("SELECT id, name, current_version_id FROM decks WHERE id = ?", [int(data["deck"])])
        if not deck:
            say(f"{f.name}: no existe el mazo {data['deck']}")
            continue
        d = deck[0]
        in_deck = {r["name"] for r in db.query("SELECT name FROM deck_cards WHERE version_id = ?", [d["current_version_id"]])}
        items = [i for i in data.get("items", []) if i.get("kind") in KINDS]
        for i in items:
            if i.get("out") and i["out"] not in in_deck:
                say(f"{f.name}: «{i['out']}» no está en {d['name']}")
        names = {i["in"] for i in items if i.get("in")}
        if names:
            pipe.fetch_missing(names)
        reps = data.get("replaces") or []
        for rep in ([reps] if isinstance(reps, str) else reps):
            db.execute("DELETE FROM review_items WHERE review_id IN (SELECT id FROM reviews WHERE source_key = ?)", [rep])
            db.execute("DELETE FROM reviews WHERE source_key = ?", [rep])
        qs = [q if isinstance(q, dict) else {"q": q, "options": []} for q in data.get("questions", [])]
        ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
        rid = db.query("INSERT INTO reviews (deck_id, source_key, summary, questions, version_id, created_at) VALUES (?,?,?,?,?,?) RETURNING id",
                       [d["id"], f.name, data.get("summary", ""), json.dumps(qs, ensure_ascii=False), d["current_version_id"], ts])[0]["id"]
        for pos, i in enumerate(items, 1):
            db.execute("INSERT INTO review_items (review_id, pos, kind, card_in, card_out, src, short, reason, area) VALUES (?,?,?,?,?,?,?,?,?)",
                       [rid, pos, i["kind"], i.get("in"), i.get("out"), i.get("src"), i.get("short"), i.get("reason", ""), i.get("area")])
        db.execute("UPDATE review_requests SET done_at = ? WHERE deck_id = ? AND done_at IS NULL", [ts, d["id"]])
        say(f"Revisión cargada: {d['name']} · {len(items)} puntos")
        n += 1
    return n
