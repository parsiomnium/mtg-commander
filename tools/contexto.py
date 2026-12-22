"""Contexto para que Claude revise un mazo (solo lectura). Lo imprime en el log.

    cd job && python ../tools/contexto.py pendientes      # pedidos de revisión y mazos con novedades
    cd job && python ../tools/contexto.py <deck_id>       # todo lo que hace falta para revisar ese mazo
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "job"))
from mtgjob.__main__ import open_db  # noqa: E402
from mtgjob.decklist import BASIC_LANDS, slugify  # noqa: E402

db = open_db(None)
q = db.query
J = lambda s, d=None: json.loads(s) if s else d  # noqa: E731


def chunks(xs, n=90):
    xs = list(xs)
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def cardinfo(names):
    out = {}
    for part in chunks(names):
        for r in q(f"SELECT name, mana_cost, cmc, type_line, color_identity, is_land, game_changer, COALESCE(roles_override, roles) AS roles, oracle_text, power, toughness FROM cards WHERE name IN ({','.join('?' * len(part))})", part):
            out[r["name"]] = r
    return out


def pendientes():
    print("== Pedidos de revisión pendientes")
    for r in q("SELECT r.id, r.deck_id, d.name, r.note, r.created_at FROM review_requests r JOIN decks d ON d.id = r.deck_id WHERE r.done_at IS NULL ORDER BY r.id"):
        print(f"PEDIDO mazo={r['deck_id']} {r['name']} · {r['created_at']} · {r['note'] or ''}")
    print("== Novedades desde la última revisión (partidas, cambios o notas)")
    for d in q("SELECT id, name, user_id FROM decks ORDER BY id"):
        last = q("SELECT MAX(created_at) AS t FROM reviews WHERE deck_id = ?", [d["id"]])[0]["t"] or ""
        g = q("SELECT COUNT(*) AS n FROM games WHERE deck_id = ? AND created_at > ?", [d["id"], last])[0]["n"]
        c = q("SELECT COUNT(DISTINCT version_id) AS n FROM changes WHERE deck_id = ? AND created_at > ?", [d["id"], last])[0]["n"]
        j = q("SELECT COUNT(*) AS n FROM journal WHERE deck_id = ? AND created_at > ?", [d["id"], last])[0]["n"]
        ans = q("SELECT COUNT(*) AS n FROM review_items i JOIN reviews r ON r.id = i.review_id WHERE r.deck_id = ? AND i.answered_at > ?", [d["id"], last])[0]["n"]
        print(f"MAZO {d['id']} {d['name']} · última revisión {last or 'nunca'} · partidas {g} · versiones {c} · notas {j} · respuestas {ans}")


def mazo(did: int):
    d = q("SELECT * FROM decks WHERE id = ?", [did])[0]
    uid = 1  # colección compartida (COL = 1): inventario, compras y «no me gusta» son de la persona 1
    cmds = J(d["commanders"], [])
    slug = slugify(cmds[0]) if cmds else ""
    rows = q("SELECT name, quantity FROM deck_cards WHERE version_id = ?", [d["current_version_id"]])
    names = [r["name"] for r in rows]
    ci = cardinfo(names)
    ed = {r["card_name"]: r for r in q("SELECT card_name, inclusion, synergy FROM edhrec_cards WHERE slug = ?", [slug])}
    em = q("SELECT num_decks, role_avgs FROM edhrec_commander WHERE slug = ?", [slug])
    keeps = {r["card_name"]: r["reason"] for r in q("SELECT card_name, reason FROM deck_keeps WHERE deck_id = ?", [did])}
    prof = J(d.get("profile"), {}) or {}
    print(f"== MAZO {did} · {d['name']} · comandante {cmds} · identidad {d['color_identity']} · rol {d.get('role')} · bracket objetivo {d.get('target_bracket')} · tope US$ {d.get('max_card_usd')}")
    print(f"Estrategia (nota): {d.get('strategy_note') or '—'} · plan: {d.get('plan') or '—'}")
    print("Perfil:", json.dumps(prof, ensure_ascii=False))
    th = q("SELECT * FROM deck_themes WHERE deck_id = ?", [did])
    print("Estrategias elegidas:", json.dumps(th, ensure_ascii=False)[:600])
    if em:
        print(f"EDHREC: {em[0]['num_decks']} mazos · promedios {em[0]['role_avgs']}")
    total = sum(r["quantity"] for r in rows)
    print(f"Cartas: {total}")
    print("== Lista (cant · nombre · coste · tipo · funciones · EDHREC incl/sinergia · fija · texto)")
    for r in sorted(rows, key=lambda r: (ci.get(r["name"], {}).get("is_land", 0), ci.get(r["name"], {}).get("cmc", 0), r["name"])):
        c = ci.get(r["name"], {})
        e = ed.get(r["name"])
        txt = (c.get("oracle_text") or "").replace("\n", " ")
        print(f"C {r['quantity']} · {r['name']} · {c.get('mana_cost') or ''} · {c.get('type_line', '')} · {','.join(J(c.get('roles'), []))} · "
              f"{(str(round(e['inclusion'])) + '%/' + str(round(e['synergy']))) if e else 'sin dato'} · {'FIJA: ' + (keeps[r['name']] or 's/motivo') if r['name'] in keeps else ''} · "
              f"{'' if r['name'] in BASIC_LANDS else txt[:260]}")
    print("== Historial de cambios (más nuevo primero)")
    for v in q("SELECT v.id, v.note, v.created_at FROM deck_versions v WHERE v.deck_id = ? ORDER BY v.id DESC LIMIT 15", [did]):
        ch = q("SELECT card_name, direction, quantity, reason FROM changes WHERE version_id = ?", [v["id"]])
        print(f"V {v['id']} {v['created_at'][:10]} {v['note'] or ''}: " + "; ".join(f"{'+' if x['direction'] == 'in' else '-'}{x['quantity']} {x['card_name']} ({x['reason'] or ''})" for x in ch))
    print("== Partidas")
    for g in q("SELECT * FROM games WHERE deck_id = ? ORDER BY played_on DESC, id DESC LIMIT 30", [did]):
        print(f"G {g['played_on']} · {g['players']} jug · puesto {g['place']} · turno {g['turn']} · {g['how'] or ''} · faltó {g.get('lacked')} · nota: {g['note'] or ''} · cartas {g['cards']}")
    print("== Bitácora")
    for j in q("SELECT body, created_at FROM journal WHERE deck_id = ? ORDER BY id DESC LIMIT 20", [did]):
        print(f"N {j['created_at'][:10]}: {j['body']}")
    print("== Revisiones anteriores y respuestas")
    for rv in q("SELECT id, summary, questions, answers, created_at FROM reviews WHERE deck_id = ? ORDER BY id DESC LIMIT 5", [did]):
        print(f"R {rv['id']} {rv['created_at'][:10]}: {rv['summary']} · preguntas {rv['questions']} · respuestas {rv['answers']}")
        for i in q("SELECT * FROM review_items WHERE review_id = ? ORDER BY pos", [rv["id"]]):
            print(f"  I [{i.get('area') or '-'}] {i['kind']} entra={i['card_in']} sale={i['card_out']} · {i['status']} · respuesta: {i['answer'] or ''}")
    print("== Rechazos de siempre (no volver a proponer sin un motivo nuevo)")
    for i in q("SELECT i.card_in, i.card_out, i.answer FROM review_items i JOIN reviews r ON r.id = i.review_id WHERE r.deck_id = ? AND i.status = 'rechazada'", [did]):
        print(f"X entra={i['card_in']} sale={i['card_out']} · {i['answer'] or ''}")
    print("== Cartas que no le gustan")
    for r in q("SELECT card_name, reason FROM card_prefs WHERE user_id = ?", [uid]):
        print(f"P {r['card_name']}: {r['reason'] or ''}")
    # Colección libre en la identidad del mazo
    ident = set(d["color_identity"] or "")
    free = {r["card_name"]: r["free_qty"] for r in q("SELECT card_name, free_qty FROM inventory WHERE user_id = ? AND known = 1 AND free_qty > 0", [uid])}
    fi = cardinfo(free)
    other = defaultdict(list)
    for r in q("SELECT d.id, d.name, dc.name AS card FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id WHERE d.id != ?", [did]):
        other[r["card"]].append(r["name"].split(",")[0])
    print("== Colección libre que cabe en la identidad (nombre · libre · coste · tipo · funciones · EDHREC con este comandante)")
    cand = [(n, c) for n, c in fi.items() if set(c["color_identity"] or "") <= ident and n not in names and n not in BASIC_LANDS]
    cand.sort(key=lambda x: -(ed.get(x[0], {}).get("inclusion") or 0))
    for n, c in cand[:220]:
        e = ed.get(n)
        print(f"L {n} · {free[n]} · {c.get('mana_cost') or ''} · {c['type_line']} · {','.join(J(c['roles'], []))} · {(str(round(e['inclusion'])) + '%/' + str(round(e['synergy']))) if e else 'sin dato'} · {(c.get('oracle_text') or '').replace(chr(10), ' ')[:160]}")
    print("== Muy jugadas con este comandante que no están en el mazo (y dónde están si las tiene)")
    pr = {r["card_name"]: r["usd"] for r in q("SELECT card_name, usd FROM prices WHERE card_name IN (SELECT card_name FROM edhrec_cards WHERE slug = ?)", [slug])}
    for n, e in sorted(ed.items(), key=lambda x: -x[1]["inclusion"])[:60]:
        if n in names:
            continue
        where = "libre" if n in free else ("en " + ", ".join(other[n]) if n in other else "no la tiene")
        print(f"E {n} · {round(e['inclusion'])}%/{round(e['synergy'])} · {where} · US$ {pr.get(n)}")


def precon(qry: str):
    """Cuánto de un precon se puede rearmar con la colección (libres y en mazos)."""
    pls = q("SELECT p.file_name, p.cards, p.commanders, i.name, i.release_date FROM precon_lists p LEFT JOIN precon_index i ON i.file_name = p.file_name WHERE p.commanders LIKE ? OR i.name LIKE ?", [f"%{qry}%", f"%{qry}%"])
    inv = {r["card_name"]: r for r in q("SELECT card_name, free_qty FROM inventory WHERE user_id = 1 AND known = 1")}
    where = defaultdict(list)
    for r in q("SELECT d.name, dc.name AS card, dc.quantity FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id"):
        where[r["card"]].append(r["name"].split(",")[0])
    for p in pls:
        cards = J(p["cards"], {})
        print(f"== PRECON {p['name']} ({p['release_date']}) · comandantes {p['commanders']} · {sum(cards.values())} cartas")
        info = cardinfo(cards)
        for n, qn in sorted(cards.items()):
            c = info.get(n, {}); i = inv.get(n)
            basic = n in BASIC_LANDS
            print(f"P {qn} · {n} · {'básica' if basic else ''} · libres {i['free_qty'] if i else 0} · en {', '.join(where.get(n, [])) or '-'} · {c.get('type_line','')} · {','.join(J(c.get('roles'), []))}")


def pool(ident: str):
    """Cartas libres dentro de una identidad de color (para armar un mazo nuevo)."""
    free = {r["card_name"]: r["free_qty"] for r in q("SELECT card_name, free_qty FROM inventory WHERE user_id = 1 AND known = 1 AND free_qty > 0")}
    fi = cardinfo(free)
    ok = set(ident.upper())
    for n, c in sorted(fi.items(), key=lambda x: (x[1].get("is_land", 0), x[1].get("cmc") or 0, x[0])):
        if set(c["color_identity"] or "") <= ok and n not in BASIC_LANDS:
            print(f"F {free[n]} · {n} · {c.get('mana_cost') or ''} · {c['type_line']} · {','.join(J(c['roles'], []))} · {(c.get('oracle_text') or '').replace(chr(10), ' ')[:150]}")


def check(names: list[str]):
    """Para cada carta: copias libres y en qué mazos está."""
    inv = {r["card_name"]: r["free_qty"] for r in q("SELECT card_name, free_qty FROM inventory WHERE user_id = 1 AND known = 1")}
    where = defaultdict(list)
    for r in q("SELECT d.name, dc.name AS card, dc.quantity FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id"):
        where[r["card"]].append(f"{r['name'].split(',')[0]}×{r['quantity']}")
    for n in names:
        print(f"K {n} · libres {inv.get(n, 0)} · en {', '.join(where.get(n, [])) or '-'}")


def precons_for(ident: str):
    """Precons cuyas cartas sirven a una identidad: cuántas caben, cuántos equipos/auras."""
    ok = set(ident.upper())
    for p in q("SELECT p.file_name, p.cards, p.commanders, i.name, i.release_date FROM precon_lists p LEFT JOIN precon_index i ON i.file_name = p.file_name"):
        cards = J(p["cards"], {})
        names = [n for n in cards if n not in BASIC_LANDS]
        info = cardinfo(names)
        fit = [n for n in names if n in info and set(info[n]["color_identity"] or "") <= ok]
        if len(fit) < 35:
            continue
        eq = [n for n in fit if "Equipment" in (info[n]["type_line"] or "") or "Aura" in (info[n]["type_line"] or "")]
        print(f"PC {len(fit)} caben · {len(eq)} equipos/auras · {p['name']} ({p['release_date']}) · {p['commanders']} · {', '.join(eq[:12])}")


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    arg = sys.argv[1] if len(sys.argv) > 1 else "pendientes"
    if arg.startswith("precons:"):
        precons_for(arg[8:])
    elif arg.startswith("check:"):
        check([x.strip() for x in arg[6:].split("|") if x.strip()])
    elif arg.startswith("pool:"):
        pool(arg[5:])
    elif arg.startswith("precon:"):
        precon(arg[7:])
    else:
        pendientes() if arg == "pendientes" else mazo(int(arg))
