"""Informe de solo lectura: estado de los mazos y qué cartas de la colección los mejorarían.

No escribe nada en la base. Uso (en GitHub Actions, con las mismas variables que el job):
    cd job && python ../tools/analisis.py [user_id]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "job"))

from mtgjob.__main__ import open_db  # noqa: E402
from mtgjob.config import ROLE_LABELS  # noqa: E402
from mtgjob.decklist import BASIC_LANDS  # noqa: E402
from mtgjob.pipeline import Pipeline  # noqa: E402

UID = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 1
SOLO = sys.argv[2] if len(sys.argv) > 2 else ""    # "temas": solo el informe de temas
RESERVADOS = ("Captain America",)          # mazos que no se tocan


def main() -> None:
    sys.stdout.reconfigure(line_buffering=True)
    db = open_db(None)
    pipe = Pipeline(db, log=lambda *a: None)
    decks = [d for d in pipe.load_decks() if (d.get("user_id") or 1) == UID]
    brk = {r["deck_id"]: r for r in db.query("SELECT * FROM bracket")}
    extra = {d["id"]: {"bracket": brk[d["id"]]["computed"]} for d in decks if d["id"] in brk}
    eng = pipe.build_engine(decks, extra, UID)
    cards = eng.ctx.cards
    usd = lambda n: (eng.ctx.prices.get(n) or {}).get("usd") or 0  # noqa: E731
    inv = eng.ctx.inventory
    by_id = {d.id: d for d in eng.decks}
    raw = {d["id"]: d for d in decks}
    reserved = {d.id for d in eng.decks if d.name.startswith(RESERVADOS)}
    principals = [d for d in eng.decks if d.tier == "principal"]
    secondaries = [d for d in eng.decks if d.tier != "principal"]

    def nonland(d):
        return [n for n in d.cards if n not in BASIC_LANDS and not (cards.get(n) or {}).get("is_land")]

    def core(n, d):
        return eng.terms(n, d)["core"]

    def incl(n, d):
        return eng.terms(n, d)["inclusion"]

    if SOLO.startswith("sug:"):
        for nm in SOLO[4:].split(","):
            sug(db, eng, cards, nm.strip())
        return
    if SOLO.startswith("salidas:"):
        _, target, src = SOLO.split(":", 2)
        salidas(db, eng, cards, target.strip(), src.strip())
        return
    if SOLO.startswith("comprar:"):
        owned = eng.owned_names() | {n for x in eng.decks for n in x.cards}
        print("=" * 100)
        for dn in SOLO[8:].split(","):
            d = next(x for x in eng.decks if x.name.lower().startswith(dn.strip().lower()))
            rows = []
            for n, st in (eng.ctx.edhrec.get(d.slug) or {}).items():
                c = cards.get(n) or {}
                if n in owned or n in BASIC_LANDS or c.get("game_changer") or eng._over_budget(n, d):
                    continue
                usd = c.get("usd")
                if usd is not None and usd > 3:
                    continue
                t = eng.terms(n, d) if c else None
                if t and t.get("plan") and t["plan"]["off"]:
                    continue
                rows.append((st.get("inclusion", 0), n, usd))
            rows.sort(reverse=True)
            print(f"COMPRAR {d.name}: " + " | ".join(f"{n} ({i:.0f}%, US${u})" for i, n, u in rows[:15]))
        return
    if SOLO.startswith("tengo:"):
        owned = eng.owned_names()
        targets = [x for x in eng.decks if x.name.lower().startswith(("kwia", "ingris", "oloro", "captain", "lathril", "commander sp"))]
        print("=" * 100)
        for n in [x.strip() for x in SOLO[6:].split("|") if x.strip()]:
            c = cards.get(n) or {}
            where = [x.name.split(",")[0][:12] for x in eng.decks if n in x.cards]
            fits = []
            for d in targets:
                if c and not set(c.get("color_identity", "")) <= set(d.identity):
                    continue
                try:
                    t = eng.terms(n, d)
                    pl = t.get("plan") or {}
                    fits.append(f"{d.name.split(',')[0][:8]} {t['inclusion']}%{' OFF' if pl.get('off') else ''}")
                except Exception:
                    fits.append(f"{d.name.split(',')[0][:8]} ?")
            print(f"{n} · {'TENGO' if n in owned else 'no'} · mazos {where} · en datos {bool(c)} · {' | '.join(fits)}")
        return
    if SOLO.startswith("llegaron"):
        owned = eng.owned_names()
        print("=" * 100)
        for r in db.query("SELECT card_name, status_at FROM wishlist WHERE user_id = 1 AND status = 'llego' ORDER BY status_at DESC"):
            print(f"{r['card_name']} · {r['status_at']} · {'TENGO' if r['card_name'] in owned else 'NO en colección'}")
        return
    if SOLO.startswith("probar:"):
        _, dn, names = SOLO.split(":", 2)
        d = next(x for x in eng.decks if x.name.lower().startswith(dn.strip().lower()))
        from mtgjob.http import request_json
        from mtgjob.sources import edhrec
        from mtgjob.decklist import slugify
        owned = eng.owned_names()
        in99 = set(d.cards)
        print("=" * 100)
        print(f"MAZO {d.name} · {len(in99)} nombres en el mazo")
        for n in [x.strip() for x in names.split("|") if x.strip()]:
            sc = request_json("https://api.scryfall.com/cards/named?exact=" + __import__("urllib.parse").parse.quote(n), min_interval=0.2) or {}
            txt = sc.get("oracle_text") or " // ".join(f.get("oracle_text", "") for f in sc.get("card_faces", []))
            pg = edhrec.fetch_commander(slugify(n)) or {"cards": [], "num_decks": 0}
            inc = {c["name"]: c["inclusion"] for c in pg["cards"]}
            hit = [c for c in in99 if inc.get(c, 0) >= 10]
            add = sorted(((v, c) for c, v in inc.items() if c not in in99 and c in owned and c not in BASIC_LANDS), reverse=True)[:10]
            print(f"\n## {n} [{''.join(sc.get('color_identity', []))}] {sc.get('mana_cost')} · US${(sc.get('prices') or {}).get('usd')} · rank {sc.get('edhrec_rank')} · mazos EDHREC {pg['num_decks']} · {'TENGO' if n in owned else 'no'}")
            print(f"   texto: {txt.replace(chr(10), ' ')[:400]}")
            print(f"   del mazo actual que se juegan con él (>=10%): {len(hit)} → {', '.join(sorted(hit)[:25])}")
            print(f"   tuyas fuera del mazo muy jugadas: {', '.join(f'{c} {v:.0f}%' for v, c in add)}")
        return
    if SOLO.startswith("carta:"):
        _, dn, names = SOLO.split(":", 2)
        d = next(x for x in eng.decks if x.name.lower().startswith(dn.strip().lower()))
        from mtgjob import plan as P
        print("=" * 100)
        for n in [x.strip() for x in names.split(",")]:
            c = cards.get(n) or {}
            t = eng.terms(n, d)
            print(f"{n} · {c.get('type_line')} · poder {c.get('power')} · funciones {eng.roles(n)} · tags {sorted(eng._tags.get(n, []))}")
            print(f"   texto: {(c.get('oracle_text') or '').replace(chr(10), ' ')[:220]}")
            print(f"   wins {P.wins_of(c)} · recursos {P.resources_of(c)} · plan {t.get('plan')} · comandante {t['commander_tags']} · núcleo {t['core']} · EDHREC {t['inclusion']} ({t['edhrec']}) · pool {n in eng._out_pool(d)}")
        return
    if SOLO.startswith("tierras:"):
        d = next(x for x in eng.decks if x.name.lower().startswith(SOLO[8:].strip().lower()))
        print("=" * 100)
        for c in d.commanders:
            print(f"COMANDANTE {c}: {(cards.get(c) or {}).get('oracle_text')}")
        lands = sorted((n, q) for n, q in d.cards.items() if (cards.get(n) or {}).get("is_land"))
        print(f"TIERRAS {sum(q for _, q in lands)} · nombres distintos {len(lands)}")
        for n, q in lands:
            print(f"   {q}× {n} — {(cards.get(n) or {}).get('type_line')} — {((cards.get(n) or {}).get('oracle_text') or '').replace(chr(10), ' ')[:120]}")
        tx = [n for n in d.cards if 'land' in ((cards.get(n) or {}).get('oracle_text') or '').lower() and not (cards.get(n) or {}).get('is_land')]
        print("CARTAS QUE HABLAN DE TIERRAS: " + " | ".join(tx))
        free = [n for n, r in inv.items() if r.get("free_qty") and (cards.get(n) or {}).get("is_land") and set((cards.get(n) or {}).get("color_identity", "")) <= set(d.identity) and n not in d.cards and n not in BASIC_LANDS]
        print("TIERRAS LIBRES EN COLORES: " + " | ".join(sorted(free)))
        other = sorted({(n, x.name.split(',')[0][:14], x.role) for x in eng.decks if x.id != d.id for n in x.cards if (cards.get(n) or {}).get("is_land") and n not in BASIC_LANDS and n not in d.cards and set((cards.get(n) or {}).get("color_identity", "")) <= set(d.identity)})
        print("TIERRAS EN OTROS MAZOS: " + " | ".join(f"{n} ({m}, {r})" for n, m, r in other))
        return
    if SOLO.startswith("scry:"):
        scry(inv, eng, SOLO[5:])
        return
    if SOLO.startswith("comandantes:"):
        comandantes(eng, inv, cards, usd, SOLO.split(":", 1)[1])
        return
    if SOLO.startswith("mazo:"):
        for nm in SOLO[5:].split(","):
            mazo(db, eng, inv, cards, usd, brk, nm.strip())
        return
    if SOLO.startswith("buscar"):
        buscar(eng, inv, cards)
        return
    if SOLO == "temas":
        temas(eng, inv, cards, usd)
        return
    print("=" * 100)
    print("1. MAZOS")
    print("id | mazo | nivel | prio | bracket calc/fijo | GC | cartas | USD | valor medio | incl. media | débiles(<5%)")
    for d in eng.decks:
        nl = nonland(d)
        avgc = sum(core(n, d) for n in nl) / max(1, len(nl))
        avgi = sum(incl(n, d) for n in nl) / max(1, len(nl))
        weak = [n for n in nl if incl(n, d) < 5 and n not in d.kept]
        gc = sum(1 for n in d.cards if (cards.get(n) or {}).get("game_changer"))
        val = sum(usd(n) * q for n, q in d.cards.items())
        b = brk.get(d.id, {})
        print(f"{d.id} | {d.name[:28]} | {d.tier} | {d.priority or '-'} | {b.get('computed', '?')}/{raw[d.id].get('bracket_override') or '-'} "
              f"| {gc} | {d.total} | {val:.0f} | {avgc:.1f} | {avgi:.1f} | {len(weak)}")

    print("=" * 100)
    print("2. BRACKET: criterios por mazo (lo que sube el nivel)")
    for d in eng.decks:
        b = brk.get(d.id)
        if not b:
            continue
        try:
            crit = json.loads(b["criteria"])
        except (TypeError, ValueError):
            crit = {}
        parts = []
        for k, v in (crit.items() if isinstance(crit, dict) else []):
            if isinstance(v, dict):
                cs = v.get("cards") or v.get("list") or []
                n = v.get("count", len(cs) if isinstance(cs, list) else "")
                if n:
                    parts.append(f"{k}={n} {cs[:8] if isinstance(cs, list) else ''}")
            elif v:
                parts.append(f"{k}={v}")
        print(f"- {d.name[:28]} (calc {b['computed']}): " + "; ".join(parts))

    print("=" * 100)
    print("3. PRINCIPALES: funciones, cartas más débiles y mejores cartas disponibles")
    for d in principals:
        have = eng._roles_have.get(d.id, {})
        print(f"\n## {d.name}  [{d.identity}]  perfil ramp+{d.ramp_bonus}")
        print("Funciones: " + " · ".join(f"{ROLE_LABELS.get(r, r)} {have.get(r, 0)} ({rg['lo']:.0f}-{rg['hi']:.0f})"
                                         for r, rg in d.ranges.items()))
        nl = sorted(nonland(d), key=lambda n: core(n, d))
        print("Más débiles (valor, incl %, funciones, fijada):")
        for n in nl[:15]:
            print(f"   {core(n, d):6.1f} {incl(n, d):5.1f}%  {n}  {eng.roles(n)}{' [fijada]' if n in d.kept else ''}")
        cands = []
        for n in set(inv) | {c for x in eng.decks for c in x.cards}:
            c = cards.get(n)
            if not c or n in d.cards or n in BASIC_LANDS or c.get("is_land") or n in d.commanders:
                continue
            if not set(c.get("color_identity") or "") <= set(d.identity):
                continue
            if not c.get("legal_commander", 1):
                continue
            src = []
            if (inv.get(n) or {}).get("free_qty"):
                src.append(f"libre×{inv[n]['free_qty']}")
            for x in eng.decks:
                if x.id != d.id and n in x.cards:
                    src.append(f"{x.name.split(',')[0][:14]}({core(n, x):.0f}){'*' if x.id in reserved else ''}")
            if not src:
                continue
            cands.append((core(n, d), incl(n, d), n, eng.roles(n), src, bool(c.get("game_changer"))))
        cands.sort(reverse=True)
        print("Mejores disponibles (valor aquí, incl %, carta, funciones, de dónde (valor allá), GC):")
        for v, i, n, r, src, gc in cands[:35]:
            print(f"   {v:6.1f} {i:5.1f}%  {n}  {r}  <- {', '.join(src)}{' GC' if gc else ''}")

    print("=" * 100)
    print("4. SECUNDARIOS: calidad propia y cuánto aportarían a los principales si se desarman")
    owned_all = set(n for n, r in inv.items() if r.get("free_qty")) | {c for x in eng.decks for c in x.cards}
    for d in secondaries:
        nl = nonland(d)
        avgc = sum(core(n, d) for n in nl) / max(1, len(nl))
        useful = []
        for n in d.cards:
            best = max(((core(n, p), p.name.split(",")[0]) for p in principals
                        if n not in p.cards and set((cards.get(n) or {}).get("color_identity") or "") <= set(p.identity)),
                       default=None)
            if best and best[0] >= 35:
                useful.append((round(best[0]), n, best[1], round(core(n, d))))
        useful.sort(reverse=True)
        top = sorted(((r["inclusion"], nm) for nm, r in eng.ctx.edhrec.get(d.slug or "", {}).items()
                      if nm not in BASIC_LANDS), reverse=True)[:60]
        own_top = [nm for _, nm in top if nm in owned_all]
        in_deck = [nm for _, nm in top if nm in d.cards]
        val = sum(usd(n) * q for n, q in d.cards.items())
        print(f"\n## {d.name}  [{d.identity}]  prio {d.priority or '-'}  USD {val:.0f}  valor medio {avgc:.1f}"
              f"{'  (RESERVADO)' if d.id in reserved else ''}")
        print(f"   Top 60 EDHREC del comandante: en el mazo {len(in_deck)}, en la colección (cualquier lugar) {len(own_top)}")
        missing_owned = [nm for nm in own_top if nm not in d.cards]
        if missing_owned:
            print(f"   Del top 60 que tienes en otro lado: {missing_owned[:15]}")
        print(f"   Cartas que sirven a un principal (valor ≥35 allá): {len(useful)}")
        for v, n, p, here in useful[:20]:
            print(f"      {v:4d} en {p:<12} (aquí {here:3d})  {n}")

    print("=" * 100)
    print("5. COPIAS LIBRES con más valor para algún mazo")
    free = []
    for n, r in inv.items():
        if not r.get("free_qty"):
            continue
        c = cards.get(n)
        if not c or n in BASIC_LANDS:
            continue
        best = max(((core(n, x), x.name.split(",")[0]) for x in eng.decks
                    if n not in x.cards and set(c.get("color_identity") or "") <= set(x.identity)), default=None)
        if best:
            free.append((round(best[0]), n, best[1], usd(n)))
    free.sort(reverse=True)
    for v, n, dn, u in free[:40]:
        print(f"   {v:4d}  {n}  -> {dn}  (USD {u:.2f})")

    print("=" * 100)
    print("7. GAME CHANGERS en la colección, combos y tamaño de muestra EDHREC")
    gcs = {}
    for n, r in inv.items():
        if r.get("free_qty") and (cards.get(n) or {}).get("game_changer"):
            gcs.setdefault(n, []).append(f"libre×{r['free_qty']}")
    for x in eng.decks:
        for n in x.cards:
            if (cards.get(n) or {}).get("game_changer"):
                gcs.setdefault(n, []).append(x.name.split(",")[0][:16])
    for n, w in sorted(gcs.items()):
        print(f"   GC {n} [{(cards.get(n) or {}).get('color_identity') or 'C'}]: {', '.join(w)}")
    for r in db.query("SELECT deck_id, kind, cards FROM combos WHERE kind = 'incluido'"):
        if r["deck_id"] in by_id:
            print(f"   combo en {by_id[r['deck_id']].name[:20]}: {r['cards']}")
    for x in eng.decks:
        m = eng.ctx.edhrec_meta.get(x.slug or "", {}) if hasattr(eng.ctx, "edhrec_meta") else {}
        print(f"   EDHREC {x.name[:24]}: {m.get('num_decks', '?')} mazos, {len(eng.ctx.edhrec.get(x.slug or '', {}))} cartas")
    print(f"   Copias libres en total: {sum(r.get('free_qty') or 0 for r in inv.values())} ({sum(1 for r in inv.values() if r.get('free_qty'))} distintas)")

    print("=" * 100)
    print("8. PRECONS: parecido de cada mazo con el precon de su comandante")
    pl = {r["file_name"]: r for r in db.query("SELECT i.file_name, i.name, i.commanders, l.cards FROM precon_index i "
                                               "JOIN precon_lists l ON l.file_name = i.file_name")}
    for x in eng.decks:
        best = None
        for f, r in pl.items():
            if x.commanders[0] in json.loads(r["commanders"] or "[]") and "Collector" not in r["name"]:
                off = {n.split(" // ")[0].lower() for n in json.loads(r["cards"]) if n not in BASIC_LANDS}
                mine = {n.split(" // ")[0].lower() for n in x.cards if n not in BASIC_LANDS}
                same = len(off & mine)
                best = (same, len(off), r["name"], raw[x.id].get("precon"))
        if best:
            print(f"   {x.name[:26]}: {best[2]} — {best[0]}/{best[1]} cartas del precon (marcado: {best[3] or 'no'})")

    print("=" * 100)
    print("9. COPIAS LIBRES por combinación de colores (no tierras) y comandantes libres de esos colores")
    combos = ["W", "U", "B", "R", "G", "WU", "WB", "WR", "WG", "UB", "UR", "UG", "BR", "BG", "RG",
              "WUB", "WUR", "WUG", "WBR", "WBG", "WRG", "UBR", "UBG", "URG", "BRG"]
    free_nl = [(n, set((cards.get(n) or {}).get("color_identity") or "")) for n, r in inv.items()
               if r.get("free_qty") and cards.get(n) and not cards[n].get("is_land") and n not in BASIC_LANDS]
    rows = []
    for c in combos:
        cs = set(c)
        pool = [n for n, ci in free_nl if ci <= cs]
        exact = [n for n, ci in free_nl if ci and ci <= cs and ci & cs]
        roles = {}
        for n in pool:
            for r in eng.roles(n):
                roles[r] = roles.get(r, 0) + 1
        cmdrs = [n for n, r in inv.items() if r.get("free_qty") and cards.get(n)
                 and "Legendary Creature" in (cards[n].get("type_line") or "") and set(cards[n].get("color_identity") or "") == cs]
        rows.append((len(exact), c, len(pool), roles, cmdrs))
    for e, c, p, roles, cmdrs in sorted(rows, reverse=True):
        rs = " ".join(f"{ROLE_LABELS.get(k, k)[:5]}{v}" for k, v in sorted(roles.items()))
        print(f"   {c:<4} libres jugables {p:4d} (de color {e:4d}) | {rs} | comandantes libres: {', '.join(cmdrs[:6])}")

    return
    print("6. LEGENDARIAS LIBRES (posibles comandantes nuevos)")
    leg = []
    for n, r in inv.items():
        c = cards.get(n)
        if r.get("free_qty") and c and "Legendary Creature" in (c.get("type_line") or ""):
            leg.append((c.get("color_identity") or "C", n, usd(n)))
    for ci, n, u in sorted(leg):
        print(f"   [{ci}] {n} (USD {u:.2f})")


def sug(db, eng, cards, prefix) -> None:
    """Sugerencias nuevas de un mazo con el texto de la carta que entra y de la que sale."""
    d = next((x for x in eng.decks if x.name.lower().startswith(prefix.lower())), None)
    if not d:
        return
    txt = lambda n: ((cards.get(n) or {}).get("oracle_text") or "").replace("\n", " ")[:220]  # noqa: E731
    print("=" * 100)
    print(f"SUGERENCIAS {d.name} — comandante: {txt(d.commanders[0])}")
    print(f"Estrategias: {[t['name'] for t in d.themes]} · tags estrategia {sorted(d.strategy_tags)} · tags comandante {sorted(d.commander_tags)}")
    print(f"Total {d.total} · construyendo {d.building} · rangos {sorted(d.ranges)}")
    print(f"Plan: {d.plan} · mecánicas {sorted(d.mechanics)} · piezas fuera del pool: {len(d.cards) - len(eng._out_pool(d))}")
    for f in db.query("SELECT data, computed_at FROM deck_insights WHERE deck_id = ? AND kind = 'plan_filtered'", [d.id]):
        print(f"Filtradas ({f['computed_at']}): " + " | ".join(f"{x['card']}: {x['reason']}" for x in json.loads(f["data"])[:15]))
    fresh = [x for x in eng.suggest() if x["deck_id"] == d.id]
    print("Recalculado ahora: " + " | ".join(f"{x['card']}→{(x.get('out') or {}).get('name')} {x['gain']:.0f}" for x in fresh))
    print("Omitidas (salida repetida): " + " | ".join(f"{n}: {sw}" for i, n, sw in getattr(eng, "skipped", []) if i == d.id)[:3000])
    rows = db.query("SELECT card_name, out_name, gain, detail, updated_at FROM suggestions WHERE deck_id = ? AND status = 'nueva' ORDER BY gain DESC", [d.id])
    for r in rows:
        det = json.loads(r["detail"])
        src = det.get("source", {}).get("status")
        dons = [f"{x['deck'].split(',')[0][:12]}{'✓' if x['allowed'] else '✗'}" for x in det.get("donors", [])]
        print(f"\n+{r['gain']:.0f} [{det.get('kind_label')} · {det.get('conf')} · {r['updated_at']}] ENTRA {r['card_name']} ({(cards.get(r['card_name']) or {}).get('type_line', '')}) fuente {src} {dons}")
        print(f"   texto: {txt(r['card_name'])}")
        print(f"   por qué: {[('✓' if x['ok'] else '✗') + x['text'] for x in det.get('reasons', [])] or det.get('explain', {}).get('in')}")
        if r["out_name"]:
            print(f"   SALE {r['out_name']}: {txt(r['out_name'])}")
            print(f"   por qué sale: {det.get('explain', {}).get('out')}")
        print(f"   alternativas: {[(a['name'], a['gain']) for a in det.get('alternatives', [])]}")


def salidas(db, eng, cards, target, src) -> None:
    """Cartas que salieron de `src` (historial) evaluadas para `target`: por qué entran o no."""
    t = next(x for x in eng.decks if x.name.lower().startswith(target.lower()))
    s = next(x for x in eng.decks if x.name.lower().startswith(src.lower()))
    rows = db.query("SELECT card_name, MAX(created_at) AS at FROM changes WHERE deck_id = ? AND direction = 'out' GROUP BY card_name ORDER BY at DESC", [s.id])
    owned = eng.owned_names()
    pool = eng._out_pool(t)
    print("=" * 100)
    print(f"SALIERON DE {s.name} → evaluadas para {t.name} (pool de salida {len(pool)} cartas, min_gain {eng.min_gain})")
    for r in rows[:40]:
        n = r["card_name"]
        c = cards.get(n) or {}
        inv = eng.ctx.inventory.get(n) or {}
        where = [d.name.split(",")[0][:12] for d in eng.decks if n in d.cards]
        why = []
        if n not in owned: why.append("no figura como propia")
        if n in t.cards: why.append("ya está")
        if c.get("is_land"): why.append("tierra")
        if not c: why.append("sin datos de carta")
        elif set(c.get("color_identity", "")) - set(t.identity): why.append("fuera de colores")
        if n in t.removed: why.append("salió de este mazo")
        if eng._over_budget(n, t): why.append("sobre el tope")
        if c.get("game_changer"): why.append("game changer")
        tin = eng.terms(n, t) if c else None
        sw = sorted([x for x in (eng._swap(n, t, x, tin) for x in pool) if x], key=lambda x: -x["gain"])[:3] if tin else []
        print(f"\n{n} · {r['at'][:10]} · libre {inv.get('free_qty')} · en {where} · {(c.get('type_line') or '')[:40]} · cmc {c.get('cmc')}")
        print(f"   texto: {(c.get('oracle_text') or '').replace(chr(10), ' ')[:200]}")
        if tin:
            print(f"   núcleo {tin['core']} · EDHREC {tin['inclusion']} (dato {tin['edhrec']}) · sinergia {tin['synergy']} · estrategia {tin['strategy']} {[x['label'] for x in tin['strategy_tags']]} · comandante {[x['label'] for x in tin['commander_tags']]} · funciones {eng.roles(n)}")
        print(f"   bloqueos: {why or '-'} · mejores salidas: {[(x['x'], x['gain'], x['bal']['worse']) for x in sw]}")
        nb = sum(1 for x in pool if (y := eng._swap(n, t, x, tin)) is None) if tin else 0
        print(f"   salidas rechazadas por desordenar funciones: {nb}/{len(pool)}")


def scry(inv, eng, q) -> None:
    """Búsqueda libre en Scryfall (orden EDHREC), marcando lo que ya tienes."""
    import urllib.parse
    from mtgjob.http import request_json
    owned = set(n for n, r in inv.items() if r.get("free_qty")) | {c for x in eng.decks for c in list(x.cards) + list(x.commanders)}
    url = f"https://api.scryfall.com/cards/search?q={urllib.parse.quote(q)}&unique=cards&order=edhrec"
    res = request_json(url, min_interval=0.6)
    data = (res or {}).get("data", [])
    print("=" * 100)
    print(f"SCRYFALL «{q}»: {(res or {}).get('total_cards', 0)} cartas (primeras {min(40, len(data))})")
    for c in data[:40]:
        txt = (c.get("oracle_text") or (c.get("card_faces") or [{}])[0].get("oracle_text") or "").replace("\n", " ")
        print(f"   rank {c.get('edhrec_rank') or '-':>6} [{''.join(c.get('color_identity') or [])}] US${(c.get('prices') or {}).get('usd') or '?':>6} "
              f"{'TIENES ' if c['name'] in owned else ''}{c['name']} — {txt[:230]}")


def comandantes(eng, inv, cards, usd, prefix) -> None:
    """Comandantes que tienes (sueltos o en mazos) que podrían liderar las cartas de un mazo, con sus colores o más."""
    import re
    import urllib.parse
    from mtgjob.http import request_json
    d = next((x for x in eng.decks if x.name.lower().startswith(prefix.lower())), None)
    if not d:
        print(f"No encontré {prefix}")
        return
    ident = set(d.identity)
    nl = [n for n in d.cards if not (cards.get(n) or {}).get("is_land")]
    arts = [n for n in nl if "Artifact" in ((cards.get(n) or {}).get("type_line") or "")]
    print("=" * 100)
    print(f"MAZO {d.name} [{d.identity}] · comandante actual: {', '.join(d.commanders)}")
    print(f"   {len(nl)} cartas no tierra, {len(arts)} artefactos")
    for c in d.commanders:
        print(f"   Texto actual: {((cards.get(c) or {}).get('oracle_text') or '').replace(chr(10), ' ')[:300]}")
    where = {}
    for x in eng.decks:
        for n in list(x.cards) + list(x.commanders):
            where.setdefault(n, []).append(x.name.split(",")[0][:14])
    for n, r in inv.items():
        if r.get("free_qty"):
            where.setdefault(n, []).append(f"libre×{r['free_qty']}")
    rx = re.compile(r"artifact|equip|vehicle|treasure|construct|powerstone|clue|food|thopter", re.I)
    cands = []
    for n, w in where.items():
        c = cards.get(n)
        if not c or n in d.commanders:
            continue
        tl = c.get("type_line") or ""
        txt = c.get("oracle_text") or ""
        if not ("Legendary" in tl and "Creature" in tl) and "can be your commander" not in txt:
            continue
        ci = set(c.get("color_identity") or "")
        if not ident <= ci:
            continue
        hits = len(rx.findall(txt))
        cands.append((hits, n, "".join(x for x in "WUBRG" if x in ci), w, txt))
    names = [n for _, n, *_ in cands]
    rank = {}
    for i in range(0, len(names), 70):
        res = request_json("https://api.scryfall.com/cards/collection", method="POST",
                           body={"identifiers": [{"name": n} for n in names[i:i + 70]]}, min_interval=0.2) if names else None
        for c in (res or {}).get("data", []):
            rank[c["name"]] = c.get("edhrec_rank")
    cands.sort(key=lambda r: (-(r[0] > 0), (rank.get(r[1]) or 99999)))
    print(f"Candidatos con colores {d.identity} o más ({len(cands)}): artefactos en el texto · rank EDHREC (menor = más jugado)")
    for hits, n, ci, w, txt in cands[:60]:
        print(f"   [{ci:<5}] art{hits} rank {rank.get(n) or '-':>6}  {n} — {', '.join(w)}")
        if hits:
            print(f"            {txt.replace(chr(10), ' ')[:260]}")


def mazo(db, eng, inv, cards, usd, brk, prefix) -> None:
    """Detalle de un mazo: cartas con precio, combos, bracket y lo más jugado con su comandante (tenido o no)."""
    d = next((x for x in eng.decks if x.name.lower().startswith(prefix.lower())), None)
    if not d:
        print(f"No encontré {prefix}")
        return
    print("=" * 100)
    print(f"MAZO {d.name} [{d.identity}] nivel {d.tier} · cartas {d.total}")
    b = brk.get(d.id, {})
    print(f"Bracket calc {b.get('computed')} · criterios {b.get('criteria')}")
    have = eng._roles_have.get(d.id, {})
    print("Funciones: " + " · ".join(f"{r} {have.get(r, 0)} ({rg['lo']:.0f}-{rg['hi']:.0f})" for r, rg in d.ranges.items()))
    rows = []
    for n, q in d.cards.items():
        c = cards.get(n) or {}
        if c.get("is_land") and usd(n) < 10:
            continue
        t = eng.terms(n, d)
        rows.append((usd(n), n, q, t["core"], t["inclusion"], eng.roles(n), bool(c.get("game_changer"))))
    print("Cartas (USD CK, valor, incl %, funciones, GC) — ordenadas por precio:")
    for u, n, q, v, i, r, gc in sorted(rows, reverse=True):
        print(f"   US${u:7.2f}  {v:6.1f} {i:5.1f}%  {n}{' ×' + str(q) if q > 1 else ''}  {r}{' GC' if gc else ''}")
    print(f"   >10 USD: {sum(1 for u, *_ in rows if u > 10)} cartas")
    for r in db.query("SELECT kind, cards, missing, produces FROM combos WHERE deck_id = ? ORDER BY kind", [d.id]):
        print(f"   combo {r['kind']}: {r['cards']} falta {r['missing']} → {r['produces'][:80]}")
    owned_all = set(n for n, rr in inv.items() if rr.get("free_qty")) | {c for x in eng.decks for c in x.cards}
    top = sorted(((rr["inclusion"], nm) for nm, rr in eng.ctx.edhrec.get(d.slug or "", {}).items() if nm not in BASIC_LANDS), reverse=True)[:90]
    print("Top EDHREC del comandante que NO están en el mazo (incl %, carta, USD, dónde):")
    for inc, nm in top:
        if nm in d.cards:
            continue
        where = []
        if (inv.get(nm) or {}).get("free_qty"):
            where.append("libre")
        where += [x.name.split(",")[0][:14] for x in eng.decks if nm in x.cards]
        gc = " GC" if (cards.get(nm) or {}).get("game_changer") else ""
        print(f"   {inc:5.1f}%  {nm}  US${usd(nm):.2f}{gc}  {', '.join(where) or 'comprar'}")


def buscar(eng, inv, cards) -> None:
    """Cartas que existen (Scryfall) para la estrategia de infectar/proliferar de Ingris, con precio y si ya las tienes."""
    import urllib.parse
    from mtgjob.http import request_json
    owned = set(n for n, r in inv.items() if r.get("free_qty")) | {c for x in eng.decks for c in x.cards}
    ing = next((x for x in eng.decks if x.name.startswith("Ingris")), None)
    qs = {
        "CRIATURAS CON INFECTAR": "keyword:infect t:creature id<=br legal:commander",
        "DAN INFECTAR A OTRAS (equipos, auras, instantáneos)": "(o:\"gains infect\" or o:\"have infect\" or o:\"has infect\") id<=br legal:commander",
        "PROLIFERAR": "o:proliferate id<=br legal:commander",
        "VENENO DIRECTO (sin combate)": "o:\"poison counter\" -keyword:infect -keyword:toxic id<=br legal:commander",
    }
    for title, q in qs.items():
        url = f"https://api.scryfall.com/cards/search?q={urllib.parse.quote(q)}&unique=cards&order=usd&dir=asc"
        rows = []
        while url:
            res = request_json(url, min_interval=0.6)
            if not res:
                break
            for c in res.get("data", []):
                rows.append(c)
            url = res.get("next_page") if res.get("has_more") else None
        print("=" * 100)
        print(f"{title}: {len(rows)} cartas")
        for c in rows:
            n = c["name"]
            tag = "EN INGRIS" if ing and n in ing.cards else ("TIENES" if n in owned else "")
            usdp = (c.get("prices") or {}).get("usd") or "?"
            pt = f" {c.get('power')}/{c.get('toughness')}" if c.get("power") is not None else ""
            text = (c.get("oracle_text") or (c.get("card_faces") or [{}])[0].get("oracle_text") or "").replace("\n", " ")
            print(f"   {tag:9} US${usdp:>6}  {c.get('mana_cost') or ''} {n}{pt} — {c.get('type_line', '')[:30]} — {text[:110]}")


def temas(eng, inv, cards, usd) -> None:
    """Cartas de la colección por tema (dónde están), para pensar mazos nuevos o reenfocar uno."""
    import re
    TEMAS = {
        "infect": re.compile(r"\binfect\b", re.I),
        "toxic/veneno": re.compile(r"\btoxic\b|poison counter", re.I),
        "proliferar": re.compile(r"\bproliferate\b", re.I),
        "goblins": None,
    }
    where: dict[str, list[str]] = {}
    for x in eng.decks:
        for n in x.cards:
            where.setdefault(n, []).append(x.name.split(",")[0][:14])
    for n, r in inv.items():
        if r.get("free_qty"):
            where.setdefault(n, []).append(f"libre×{r['free_qty']}")
    for tema, rx in TEMAS.items():
        rows = []
        for n, w in where.items():
            c = cards.get(n)
            if not c or c.get("is_land"):
                continue
            t = (c.get("oracle_text") or "")
            hit = ("Goblin" in (c.get("type_line") or "") or bool(re.search(r"\bGoblins?\b", t))) if rx is None else bool(rx.search(t))
            if hit:
                rows.append((c.get("color_identity") or "C", n, ", ".join(w), c.get("type_line") or ""))
        print("=" * 100)
        print(f"TEMA {tema}: {len(rows)} cartas")
        for ci, n, w, tl in sorted(rows):
            print(f"   [{ci}] {n} — {tl[:40]} — {w}")
    print("=" * 100)
    ing = next((x for x in eng.decks if x.name.startswith("Ingris")), None)
    if ing:
        print("MAZO INGRIS (carta — tipo — funciones):")
        for n in sorted(ing.cards):
            c = cards.get(n) or {}
            print(f"   {n} — {(c.get('type_line') or '')[:45]} — {eng.roles(n)} — {(c.get('oracle_text') or '')[:90].replace(chr(10), ' ')}")


if __name__ == "__main__":
    main()
