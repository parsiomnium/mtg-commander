"""Job diario: descarga datos, calcula bracket y sugerencias, y escribe todo en la base."""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path
import traceback

from . import analysis
from .config import (BRACKET_TAGS, DEFAULT_SETTINGS, MIN_THEME_DECKS, MIN_THEME_INCLUSION, ROLE_TAGS,
                     THEMES_PER_COMMANDER)
from .db import Database
from .decklist import BASIC_LANDS, slugify
from .tags import card_tags, strategy_tags
from . import plan as plan_mod
from . import profile as deck_profile
from .engine import Context, Deck, Engine


class RealSources:
    """Fuentes reales. Los tests usan un objeto con los mismos métodos."""

    def fetch_cards(self, names):
        from .sources import scryfall
        found, missing = scryfall.fetch_cards(names)
        return [scryfall.normalize(c) for c in found], missing

    def tag_members(self, tag):
        from .sources import scryfall
        return scryfall.tag_members(tag)

    def search_names(self, query):
        from .sources import scryfall
        return scryfall.search_names(query)

    def name_from_printed(self, printed, lang="es"):
        from .sources import scryfall
        return scryfall.name_from_printed(printed, lang)

    def commander_basics(self, commander):
        from .sources import scryfall
        code = scryfall.card_set(commander)
        return {"set": code, "lands": scryfall.fullart_basics(code)}

    def edhrec_commander(self, slug):
        from .sources import edhrec
        return edhrec.fetch_commander(slug)

    def edhrec_theme(self, slug, theme):
        from .sources import edhrec
        return edhrec.fetch_theme(slug, theme)

    def edhrec_average(self, slug, theme=None):
        from .sources import edhrec
        return edhrec.fetch_average_deck(slug, theme)

    def edhrec_salt(self):
        from .sources import edhrec
        return edhrec.fetch_salt()

    def ck_prices(self):
        from .sources import prices
        return prices.card_kingdom()

    def fx(self):
        from .sources import prices
        return prices.dolar_observado()

    def mtgjson(self, path):
        from .http import request_json
        return request_json(f"https://mtgjson.com/api/v5/{path}", timeout=120)

    def scryfall_search(self, query, limit=350):
        import urllib.parse
        from .http import request_json
        url = f"https://api.scryfall.com/cards/search?q={urllib.parse.quote(query)}&unique=cards&order=edhrec"
        out = []
        while url and len(out) < limit:
            res = request_json(url, min_interval=0.6)
            if not res:
                break
            out += res.get("data", [])
            url = res.get("next_page") if res.get("has_more") else None
        return out[:limit]

    def combos(self, commanders, main):
        from .sources import spellbook
        return spellbook.find_combos(commanders, main)


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Pipeline:
    def __init__(self, db: Database, sources=None, log=print):
        self.db = db
        self.src = sources or RealSources()
        self.log = log
        self.messages: list[str] = []
        self.members: dict[str, set[str]] = {}

    def say(self, msg: str) -> None:
        self.messages.append(msg)
        self.log(msg)

    # --- lectura -------------------------------------------------------------
    def load_decks(self) -> list[dict]:
        # Los mazos que no son Commander (p. ej. Standard de 60 cartas) no pasan por el análisis de Commander
        decks = self.db.query("SELECT * FROM decks WHERE COALESCE(format, 'commander') = 'commander' ORDER BY id")
        for d in decks:
            rows = self.db.query("SELECT name, quantity, section FROM deck_cards WHERE version_id = ?",
                                 [d["current_version_id"]]) if d["current_version_id"] else []
            d["commander_list"] = json.loads(d["commanders"] or "[]")
            d["main"] = {r["name"]: r["quantity"] for r in rows if r["section"] == "main"}
        return decks

    def settings(self) -> dict[str, float]:
        s = dict(DEFAULT_SETTINGS)
        for row in self.db.query("SELECT key, value FROM settings"):
            try:
                s[row["key"]] = float(row["value"])
            except ValueError:
                pass
        return s

    def card_rows(self) -> dict[str, dict]:
        rows = self.db.query("SELECT * FROM cards")
        by_name = {r["name"]: r for r in rows}
        by_oid = {r["oracle_id"]: r for r in rows}
        for alias in self.db.query("SELECT name, oracle_id FROM card_names"):
            if alias["oracle_id"] in by_oid:
                by_name.setdefault(alias["name"], by_oid[alias["oracle_id"]])
        return by_name

    # --- escritura mínima ------------------------------------------------------
    def write_diff(self, table: str, keys: list[str], cols: list[str], rows: list[tuple], where: str = "",
                   params: list | None = None, close=None, delete: bool = True) -> int:
        """Escribe solo lo que cambió (D1 gratis permite 100.000 filas escritas al día).

        rows: tuplas en el orden keys + cols. `where` acota las filas existentes a comparar (y a borrar si ya no vienen).
        `close(old, new)` decide si dos valores son iguales (tolerancia para números que cambian un poco cada día)."""
        existing = {tuple(r[k] for k in keys): r for r in
                    self.db.query(f"SELECT {', '.join(keys + cols)} FROM {table}" + (f" WHERE {where}" if where else ""),
                                  params or [])}
        same = close or (lambda c, a, b: a == b)
        changed, seen = [], set()
        for row in rows:
            k = tuple(row[:len(keys)])
            seen.add(k)
            old = existing.get(k)
            if old is None or any(not same(c, old[c], v) for c, v in zip(cols, row[len(keys):])):
                changed.append(row)
        self.db.upsert(table, keys + cols, changed, conflict=",".join(keys))
        gone = [k for k in existing if k not in seen] if delete else []
        for k in gone:
            self.db.execute(f"DELETE FROM {table} WHERE " + " AND ".join(f"{c} = ?" for c in keys), list(k))
        return len(changed) + len(gone)

    @staticmethod
    def close_stats(col, old, new) -> bool:
        """Inclusión y sinergia: solo se reescriben si cambian al menos 1 punto; num_decks y similares no fuerzan escritura."""
        if col in ("num_decks", "potential_decks", "updated_at", "fetched_at"):
            return True
        if isinstance(old, (int, float)) and isinstance(new, (int, float)) and col in ("inclusion", "synergy", "salt", "usd"):
            tol = {"inclusion": 1.0, "synergy": 1.0, "salt": 0.05, "usd": 0.01}[col]
            return abs(old - new) < tol
        return old == new

    # --- pasos ---------------------------------------------------------------
    def sync_cards(self, decks: list[dict]) -> None:
        names = set()
        for d in decks:
            names |= set(d["main"]) | set(d["commander_list"])
        names |= {r["card_name"] for r in self.db.query("SELECT card_name FROM inventory")}
        names -= BASIC_LANDS
        self.fetch_missing(names)
        # Une las cartas de cada versión con su oracle_id y fija la identidad de color de cada mazo.
        rows = self.card_rows()
        # Solo las que aún no tienen oracle_id (cada UPDATE recorre la tabla: cuidado con el límite de lecturas de D1).
        for r in self.db.query("SELECT DISTINCT name FROM deck_cards WHERE oracle_id IS NULL"):
            card = rows.get(r["name"])
            if card:
                self.db.execute("UPDATE deck_cards SET oracle_id = ? WHERE name = ? AND oracle_id IS NULL",
                                [card["oracle_id"], r["name"]])
        for d in decks:
            ident = set()
            for c in d["commander_list"]:
                ident |= set((rows.get(c) or {}).get("color_identity", ""))
            value = "".join(x for x in "WUBRG" if x in ident)
            if value and value != d["color_identity"]:
                self.db.execute("UPDATE decks SET color_identity = ? WHERE id = ?", [value, d["id"]])
                d["color_identity"] = value

    def fetch_missing(self, names: set[str]) -> None:
        """Trae de Scryfall las cartas que no están o que aún no tienen su texto."""
        known = self.card_rows()
        # Sin texto, o criatura sin fuerza (columna nueva 13-12-2026: se completa de a poco, 1.500 por corrida)
        no_pt = sorted(n for n in names - BASIC_LANDS if n in known and known[n].get("power") is None
                       and "Creature" in (known[n].get("type_line") or ""))[:1500]
        todo = sorted({n for n in names - BASIC_LANDS if n not in known or known[n].get("oracle_text") is None} | set(no_pt))
        if not todo:
            return
        cards, missing = self.src.fetch_cards(todo)
        self.store_cards(cards)
        if missing:
            self.say(f"Scryfall no encontró: {', '.join(missing)}")
        self.say(f"Cartas desde Scryfall: {len(cards)}")

    def store_cards(self, cards: list[dict]) -> None:
        ts = now()
        cols = ["oracle_id", "name", "mana_cost", "cmc", "type_line", "color_identity", "produced_mana",
                "is_land", "game_changer", "legal_commander", "image_url", "scryfall_uri", "oracle_text", "power", "toughness",
                "updated_at"]
        self.db.upsert("cards", cols, [tuple(c.get(k) for k in cols[:-1]) + (ts,) for c in cards if c.get("oracle_id")],
                       conflict="oracle_id")
        aliases = [(a, c["oracle_id"]) for c in cards for a in c.get("aliases", [])]
        self.db.upsert("card_names", ["name", "oracle_id"], aliases, conflict="name")
        fallback = [(c["name"], c["usd"], "scryfall", ts) for c in cards if c.get("usd")]
        self.db.upsert("prices", ["card_name", "usd", "source", "updated_at"], fallback,
                       conflict="card_name", update=[])  # no pisa un precio de Card Kingdom

    def sync_roles(self) -> dict[str, set[str]]:
        members: dict[str, set[str]] = {}
        for role, tags in {**ROLE_TAGS, **BRACKET_TAGS}.items():
            names: set[str] = set()
            for tag in tags:
                got = self.src.tag_members(tag)
                if not got:
                    self.say(f"La etiqueta otag:{tag} no devolvió cartas: revisar config.ROLE_TAGS")
                names |= got
            members[role] = names
        from .gamechangers import ADDED, NEVER, REMOVED
        members["game_changers"] = (self.src.search_names("is:gamechanger") | ADDED) - REMOVED - NEVER
        # Scryfall puede tardar en reflejar el anuncio del 14-12-2026: solo toca filas que difieren.
        on, off = sorted(ADDED), sorted(REMOVED | NEVER)
        self.db.execute(f"UPDATE cards SET game_changer = 1 WHERE game_changer = 0 AND name IN ({','.join('?' * len(on))})", on)
        self.db.execute(f"UPDATE cards SET game_changer = 0 WHERE game_changer = 1 AND name IN ({','.join('?' * len(off))})", off)
        self.apply_roles(members)
        self.members = members
        return members

    def apply_roles(self, members: dict[str, set[str]]) -> None:
        # Agrupa por valor para hacer pocas consultas aunque cambien miles de cartas.
        changed: dict[str, list[str]] = {}
        for card in self.db.query("SELECT oracle_id, name, roles, oracle_text FROM cards"):
            roles = json.dumps(sorted(analysis.refine_roles(
                [r for r in ROLE_TAGS if card["name"] in members[r]], card)))
            if roles != card["roles"]:
                changed.setdefault(roles, []).append(card["oracle_id"])
        for roles, oids in changed.items():
            for i in range(0, len(oids), 90):
                part = oids[i:i + 90]
                self.db.execute(f"UPDATE cards SET roles = ? WHERE oracle_id IN ({','.join('?' * len(part))})",
                                [roles, *part])

    def sync_extra_cards(self, members: dict[str, set[str]]) -> None:
        """Cartas de EDHREC (generales y de estrategias) con imagen, texto y funciones para la web."""
        names: set[str] = set()
        for slug in {r["slug"] for r in self.db.query("SELECT slug FROM edhrec_commander")}:
            rows = self.db.query("SELECT card_name FROM edhrec_cards WHERE slug = ? ORDER BY inclusion DESC", [slug])
            # Todas las de EDHREC: así cada una tiene sus funciones para las opciones por función.
            names |= {r["card_name"] for r in rows}
        names |= {r["card_name"] for r in self.db.query(
            "SELECT tc.card_name FROM edhrec_theme_cards tc JOIN edhrec_themes t ON t.slug = tc.slug AND t.theme = tc.theme "
            "WHERE tc.inclusion >= ? OR tc.is_new = 1", [MIN_THEME_INCLUSION])}
        self.fetch_missing(names)
        self.apply_roles(members)

    # --- precons (MTGJSON) ---------------------------------------------------------
    MTGJSON = "https://mtgjson.com/api/v5"

    def sync_precons(self, decks: list[dict]) -> None:
        """Índice de mazos Commander oficiales (cada 7 días) y la lista de los precons marcados en algún mazo."""
        if not hasattr(self.src, "mtgjson"):
            return
        week = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
        last = self.db.query("SELECT value FROM settings WHERE key = 'precon_index_at'")
        if not last or last[0]["value"] < week:
            res = self.src.mtgjson("DeckList.json")
            rows = [(d["fileName"], d["name"], d.get("code"), d.get("releaseDate"))
                    for d in (res or {}).get("data", []) if d.get("type") == "Commander Deck" and d.get("fileName")]
            if rows:
                self.db.upsert("precon_index", ["file_name", "name", "code", "release_date"], rows, conflict="file_name")
                self.db.execute("INSERT INTO settings (key, value) VALUES ('precon_index_at', ?) "
                                "ON CONFLICT(key) DO UPDATE SET value = excluded.value", [now()])
                self.say(f"Precons en el índice: {len(rows)}")
        # Lista completa de cada precon (una vez): sirve para comparar y para encontrar el precon por su comandante
        have = {r["file_name"] for r in self.db.query("SELECT file_name FROM precon_lists")}
        marked = {d.get("precon") for d in decks if d.get("precon")}
        pending = [r["file_name"] for r in self.db.query("SELECT file_name FROM precon_index ORDER BY release_date DESC")
                   if r["file_name"] not in have]
        pending = sorted(marked - have) + [f for f in pending if f not in marked]
        done = 0
        for f in pending[:120]:
            res = self.src.mtgjson(f"decks/{f}.json")
            data = (res or {}).get("data") or {}
            if not data:
                continue
            cmd = [c["name"] for c in data.get("commander", [])]
            main: dict[str, int] = {}
            for c in data.get("mainBoard", []):
                n = c["name"].split(" // ")[0] if c.get("layout") in ("transform", "modal_dfc", "flip", "meld") else c["name"]
                main[n] = main.get(n, 0) + int(c.get("count") or 1)
            self.db.upsert("precon_lists", ["file_name", "commanders", "cards", "fetched_at"],
                           [(f, json.dumps(cmd), json.dumps(main), now())], conflict="file_name")
            self.db.execute("UPDATE precon_index SET commanders = ? WHERE file_name = ?", [json.dumps(cmd), f])
            done += 1
        if done:
            self.say(f"Precons bajados: {done} (faltan {max(0, len(pending) - 120)})")

    # --- mecánicas (Scryfall) --------------------------------------------------------
    def sync_mechanics(self, decks: list[dict]) -> None:
        """Cartas que existen para las mecánicas elegidas en cada mazo, por identidad de color (cada 7 días)."""
        if not hasattr(self.src, "scryfall_search"):
            return
        cat = json.loads((Path(__file__).parent / "mechanics.json").read_text())
        by_id = {d["id"]: d for d in decks}
        want = set()
        for r in self.db.query("SELECT deck_id, mechanic FROM deck_mechanics"):
            d = by_id.get(r["deck_id"])
            if d and r["mechanic"] in cat:
                ident = "".join(c for c in "WUBRG" if c in (d.get("color_identity") or ""))
                want.add((r["mechanic"], ident))
        week = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
        fresh = {(r["mechanic"], r["identity"]) for r in self.db.query(
            "SELECT mechanic, identity, MIN(fetched_at) AS f FROM mech_cards GROUP BY mechanic, identity") if r["f"] >= week}
        for mech, ident in sorted(want - fresh):
            q = f"({cat[mech]['q']}) id<={ident.lower() or 'c'} legal:commander -t:basic"
            rows = self.src.scryfall_search(q, limit=350)
            ts = now()
            self.db.execute("DELETE FROM mech_cards WHERE mechanic = ? AND identity = ?", [mech, ident])
            out = []
            for c in rows:
                face = (c.get("card_faces") or [{}])[0]
                out.append((mech, ident, c["name"], c.get("oracle_id"), c.get("mana_cost") or face.get("mana_cost"),
                            c.get("type_line"), (c.get("oracle_text") or face.get("oracle_text") or "")[:600],
                            float((c.get("prices") or {}).get("usd") or 0) or None, c.get("edhrec_rank"), ts))
            if out:
                self.db.upsert("mech_cards", ["mechanic", "identity", "card_name", "oracle_id", "mana_cost", "type_line",
                                              "oracle_text", "usd", "rank", "fetched_at"], out,
                               conflict="mechanic,identity,card_name")
            self.say(f"Mecánica {mech} [{ident}]: {len(out)} cartas")

    def store_redistribution(self, uid: int, rows: list[dict]) -> None:
        """Vista «Redistribuir»: mejor destino de cada carta disponible (se reemplaza en cada análisis)."""
        self.db.execute("DELETE FROM redistribution WHERE user_id = ?", [uid])
        if rows:
            ts = now()
            self.db.upsert("redistribution", ["user_id", "card_name", "data", "net", "computed_at"],
                           [(uid, r["card"], json.dumps(r, ensure_ascii=False), r["net"], ts) for r in rows],
                           conflict="user_id,card_name")
        self.say(f"Redistribución persona {uid}: {len(rows)} cartas")

    def store_filtered(self, engine) -> None:
        """«Filtradas por el plan»: candidatas que el cálculo vio pero van contra el plan (una fila por mazo con plan)."""
        ts = now()
        rows = [(d.id, "plan_filtered", json.dumps(engine.filtered.get(d.id, []), ensure_ascii=False), ts)
                for d in engine.decks if d.plan or engine.filtered.get(d.id)]
        if rows:
            self.db.upsert("deck_insights", ["deck_id", "kind", "data", "computed_at"], rows, conflict="deck_id,kind")

    def precon_cards(self) -> dict[str, dict[str, int]]:
        return {r["file_name"]: json.loads(r["cards"]) for r in self.db.query("SELECT file_name, cards FROM precon_lists")}

    def sync_basics(self, decks: list[dict]) -> None:
        """Arte de las tierras básicas por mazo: arte completo de la edición del comandante (se renueva cada 30 días)."""
        have = {r["deck_id"]: r for r in self.db.query("SELECT deck_id, data, computed_at FROM deck_insights WHERE kind = 'basics'")}
        limit = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
        cache: dict[str, dict] = {}
        rows = []
        for d in decks:
            if not d["commander_list"]:
                continue
            old = have.get(d["id"])
            if old and old["computed_at"] > limit and json.loads(old["data"] or "{}").get("lands"):
                continue
            cmd = d["commander_list"][0]
            if cmd not in cache:
                try:
                    cache[cmd] = self.src.commander_basics(cmd)
                except Exception as e:  # noqa: BLE001 - el arte de tierras no debe frenar el job
                    self.say(f"Tierras de {cmd}: {e}")
                    continue
            rows.append((d["id"], "basics", json.dumps(cache[cmd], ensure_ascii=False), now()))
        if rows:
            self.db.upsert("deck_insights", ["deck_id", "kind", "data", "computed_at"], rows, conflict="deck_id, kind")
            self.say(f"Tierras de arte completo: {len(rows)} mazos")

    def sync_edhrec(self, decks: list[dict], members: dict[str, set[str]]) -> None:
        for slug in sorted({slugify(d["commander_list"][0]) for d in decks if d["commander_list"]}):
            page = self.src.edhrec_commander(slug)
            if not page or not page["cards"]:
                self.say(f"EDHREC sin datos para {slug}: se mantiene lo último guardado")
                continue
            avg_deck = self.src.edhrec_average(slug) or {}
            if not avg_deck:
                self.say(f"EDHREC sin mazo promedio para {slug}: el déficit de funciones queda en 0")
            role_avgs = {r: sum(q for n, q in avg_deck.items() if n in members.get(r, set())) for r in ROLE_TAGS}
            self.db.upsert("edhrec_commander", ["slug", "num_decks", "role_avgs", "fetched_at"],
                           [(slug, page["num_decks"], json.dumps(role_avgs), now())], conflict="slug")
            n = self.write_diff("edhrec_cards", ["slug", "card_name"], ["inclusion", "synergy", "num_decks", "potential_decks", "is_new"],
                                [(slug, c["name"], c["inclusion"], c["synergy"], c["num_decks"], c["potential_decks"],
                                  int(bool(c.get("is_new")))) for c in page["cards"]],
                                where="slug = ?", params=[slug], close=self.close_stats)
            themes = page.get("themes") or []
            # El listado de estrategias solo se reescribe si cambia el nombre o el número de mazos cambia más de 10 %.
            self.write_diff("edhrec_themes", ["slug", "theme"], ["name", "num_decks"],
                            [(slug, t["theme"], t["name"], t["num_decks"]) for t in themes], where="slug = ?", params=[slug],
                            close=lambda c, a, b: a == b if c == "name" else abs((a or 0) - (b or 0)) <= max(5, 0.1 * (a or 0)),
                            delete=False)
            self.say(f"EDHREC {slug}: {len(page['cards'])} cartas ({n} cambios), {page['num_decks']} mazos, {len(themes)} estrategias")

    def sync_themes(self, decks: list[dict], top: int = THEMES_PER_COMMANDER) -> None:
        """Cartas de las estrategias: las elegidas en cada mazo y las más jugadas de cada comandante (para comparar)."""
        chosen: dict[str, set[str]] = {}
        for r in self.db.query("SELECT dt.theme, d.commanders FROM deck_themes dt JOIN decks d ON d.id = dt.deck_id"):
            cmd = json.loads(r["commanders"] or "[]")
            if cmd:
                chosen.setdefault(slugify(cmd[0]), set()).add(r["theme"])
        slugs = sorted({slugify(d["commander_list"][0]) for d in decks if d["commander_list"]})
        for slug in slugs:
            listed = self.db.query("SELECT theme, num_decks, fetched_at, role_avgs FROM edhrec_themes WHERE slug = ? "
                                   "ORDER BY num_decks DESC", [slug])
            mine = chosen.get(slug, set())
            week_ago = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
            wanted = [t["theme"] for t in listed if t["num_decks"] >= MIN_THEME_DECKS][:top]
            info = {x["theme"]: x for x in listed}
            # Una vez por semana (o si nunca se bajó): las estrategias cambian lento y cada bajada escribe filas.
            stale = lambda t: t not in info or not info[t]["fetched_at"] or info[t]["fetched_at"] < week_ago
            wanted = [t for t in wanted if stale(t)]
            wanted += sorted(t for t in mine - set(wanted) if stale(t))
            for theme in wanted:
                page = self.src.edhrec_theme(slug, theme)
                if not page or not page["cards"]:
                    self.say(f"EDHREC sin datos para la estrategia {slug}/{theme}")
                    continue
                self.write_diff("edhrec_theme_cards", ["slug", "theme", "card_name"],
                                ["inclusion", "synergy", "num_decks", "potential_decks", "is_new"],
                                [(slug, theme, c["name"], c["inclusion"], c["synergy"], c["num_decks"], c["potential_decks"],
                                  int(bool(c.get("is_new"))))
                                 for c in page["cards"] if c["inclusion"] >= MIN_THEME_INCLUSION or c.get("is_new")],
                                where="slug = ? AND theme = ?", params=[slug, theme], close=self.close_stats)
                # Cuántas cartas de cada función lleva el mazo promedio de la estrategia (para los rangos).
                avg = self.src.edhrec_average(slug, theme) or {}
                role_avgs = {r: sum(q for n, q in avg.items() if n in self.members.get(r, set())) for r in ROLE_TAGS} if avg else None
                self.db.execute("UPDATE edhrec_themes SET fetched_at = ?, role_avgs = ? WHERE slug = ? AND theme = ?",
                                [now(), json.dumps(role_avgs or {}), slug, theme])
            # Estrategias ya bajadas sin conteo por función (mazo promedio): solo se completa eso, sin reescribir cartas.
            for t in listed:
                if t["fetched_at"] and t["role_avgs"] is None and t["theme"] not in wanted:
                    avg = self.src.edhrec_average(slug, t["theme"]) or {}
                    ra = {r: sum(q for n, q in avg.items() if n in self.members.get(r, set())) for r in ROLE_TAGS} if avg else {}
                    self.db.execute("UPDATE edhrec_themes SET role_avgs = ? WHERE slug = ? AND theme = ?",
                                    [json.dumps(ra), slug, t["theme"]])
            if wanted:
                self.say(f"Estrategias {slug}: {len(wanted)} actualizadas")

    def price_names(self, names: set[str]) -> None:
        """Precio Card Kingdom (y respaldo Scryfall) de unas cartas, sin esperar al job diario."""
        try:
            ck = self.src.ck_prices()
        except Exception as e:  # noqa: BLE001
            self.say(f"Card Kingdom no respondió ({e})")
            ck = {}
        ts = now()
        rows = [(n, ck.get(n) or ck.get(n.split(" // ")[0]), "cardkingdom", ts) for n in sorted(names)
                if ck.get(n) or ck.get(n.split(" // ")[0])]
        if rows:
            self.db.upsert("prices", ["card_name", "usd", "source", "updated_at"], rows, conflict="card_name")
        self.fill_missing_prices(set(names))

    def fill_missing_prices(self, names: set[str] | None = None) -> None:
        """Toda carta debe tener precio: las que Card Kingdom no tiene toman el de Scryfall (normal, foil o etched)."""
        have = {r["card_name"] for r in self.db.query("SELECT card_name FROM prices")}
        pool = names if names is not None else {r["name"] for r in self.db.query("SELECT name FROM cards")}
        todo = sorted(n for n in pool - BASIC_LANDS if n not in have)[:300]
        if not todo:
            return
        cards, missing = self.src.fetch_cards(todo)
        self.store_cards(cards)
        sin = [n for n in todo if n not in {c["name"] for c in cards if c.get("usd")}]
        self.say(f"Precio de respaldo (Scryfall): {len(todo) - len(sin)} cartas" + (f"; sin precio: {', '.join(sin[:20])}" if sin else ""))

    def sync_prices(self) -> None:
        names = {r["card_name"] for r in self.db.query("SELECT DISTINCT card_name FROM edhrec_cards")}
        names |= {r["card_name"] for r in self.db.query(
            "SELECT DISTINCT card_name FROM edhrec_theme_cards WHERE inclusion >= ?", [MIN_THEME_INCLUSION])}
        names |= {r["name"] for r in self.db.query("SELECT name FROM cards")}
        names |= BASIC_LANDS
        try:
            ck = self.src.ck_prices()
        except Exception as e:  # noqa: BLE001 - el resto del job sigue
            self.say(f"Card Kingdom no respondió ({e}); se usan precios de respaldo")
            ck = {}
        ts = now()
        rows = []
        for n in names:
            price = ck.get(n) or ck.get(n.split(" // ")[0])
            if price:
                rows.append((n, price, "cardkingdom", ts))
        n = self.write_diff("prices", ["card_name"], ["usd", "source", "updated_at"], rows, close=self.close_stats, delete=False)
        self.say(f"Precios Card Kingdom: {len(rows)} cartas ({n} cambiaron)")
        self.fill_missing_prices()
        try:
            fx = self.src.fx()
        except Exception as e:  # noqa: BLE001 - se mantiene el último dólar guardado
            self.say(f"Dólar observado no respondió ({e}); se usa el último guardado")
            fx = None
        if fx:
            self.db.upsert("fx_rates", ["date", "clp_per_usd"], [fx], conflict="date")

    def sync_combos_and_bracket(self, decks: list[dict], members: dict[str, set[str]]) -> dict[int, dict]:
        cards = self.card_rows()
        out = {}
        for d in decks:
            if not d["commander_list"]:
                continue
            try:
                res = self.src.combos(d["commander_list"], sorted(d["main"]))
            except Exception as e:  # noqa: BLE001
                self.say(f"Commander Spellbook falló para {d['name']}: {e}")
                res = {"included": [], "almost": []}
            def row(c, kind):
                return (d["id"], c["id"], kind, json.dumps(c["cards"]), json.dumps(c.get("missing", [])), c["produces"],
                        c.get("description", ""), c.get("prereq", ""), c.get("mana_needed", ""),
                        json.dumps(c.get("uses", []), ensure_ascii=False), json.dumps(c.get("requires", []), ensure_ascii=False),
                        c.get("popularity"))
            rows = [row(c, "incluido") for c in res["included"]] + [row(c, "casi") for c in res["almost"]]
            # Solo lo que cambió (la popularidad no fuerza escritura)
            self.write_diff("combos", ["deck_id", "combo_id"],
                            ["kind", "cards", "missing", "produces", "description", "prereq", "mana_needed", "uses", "requires", "popularity"],
                            rows, where="deck_id = ?", params=[d["id"]],
                            close=lambda c, a, b: True if c == "popularity" else a == b)
            deck_rows = [(n, q, cards.get(n)) for n, q in d["main"].items()] + \
                        [(n, 1, cards.get(n)) for n in d["commander_list"]]
            b = analysis.bracket(deck_rows, res["included"], {k: members.get(k, set()) for k in BRACKET_TAGS})
            self.db.upsert("bracket", ["deck_id", "computed", "criteria", "computed_at"],
                           [(d["id"], b["level"], json.dumps(b, ensure_ascii=False), now())], conflict="deck_id")
            out[d["id"]] = {"bracket": b["level"], "almost": res["almost"]}
        return out

    def build_engine(self, decks: list[dict], extra: dict[int, dict], user_id: int | None = None) -> Engine:
        """Motor de una persona: sus mazos, sus copias libres y sus «no me gusta» (datos de cartas compartidos)."""
        if user_id is not None:
            decks = [d for d in decks if (d.get("user_id") or 1) == user_id]
        cards = self.card_rows()
        edhrec: dict[str, dict] = {}
        for r in self.db.query("SELECT slug, card_name, inclusion, synergy FROM edhrec_cards"):
            edhrec.setdefault(r["slug"], {})[r["card_name"]] = r
        meta = {r["slug"]: {"num_decks": r["num_decks"], "role_avgs": json.loads(r["role_avgs"])}
                for r in self.db.query("SELECT * FROM edhrec_commander")}
        uid = user_id if user_id is not None else 1
        inventory = {r["card_name"]: r for r in self.db.query("SELECT * FROM inventory WHERE user_id = 1")}
        prices = {r["card_name"]: {"usd": r["usd"], "source": r["source"]}
                  for r in self.db.query("SELECT * FROM prices")}
        disliked = {r["card_name"] for r in self.db.query(
            "SELECT card_name FROM card_prefs WHERE pref = 'no_me_gusta' AND user_id = 1")}
        theme_names = {(r["slug"], r["theme"]): r["name"] for r in self.db.query("SELECT slug, theme, name FROM edhrec_themes")}
        deck_themes: dict[int, list[str]] = {}
        for r in self.db.query("SELECT deck_id, theme FROM deck_themes"):
            deck_themes.setdefault(r["deck_id"], []).append(r["theme"])
        theme_cards: dict[tuple[str, str], dict[str, dict]] = {}
        for r in self.db.query("SELECT slug, theme, card_name, inclusion, synergy FROM edhrec_theme_cards"):
            theme_cards.setdefault((r["slug"], r["theme"]), {})[r["card_name"]] = r
        theme_avgs: dict[str, list[dict]] = {}
        for r in self.db.query("SELECT slug, role_avgs FROM edhrec_themes WHERE role_avgs IS NOT NULL"):
            try:
                v = json.loads(r["role_avgs"])
            except (TypeError, ValueError):
                continue
            if v:
                theme_avgs.setdefault(r["slug"], []).append(v)
        kept: dict[int, set[str]] = {}
        for r in self.db.query("SELECT deck_id, card_name FROM deck_keeps"):
            kept.setdefault(r["deck_id"], set()).add(r["card_name"])
        # Mazos precon: las cartas de la lista oficial no se proponen para sacar
        precons = self.precon_cards()
        for d in decks:
            if d.get("precon") in precons:
                front = {n.split(" // ")[0].lower(): n for n in d["main"]}
                kept.setdefault(d["id"], set()).update(front[k] for k in (n.split(" // ")[0].lower() for n in precons[d["precon"]]) if k in front)
        # Cartas que salieron de cada mazo (historial de listas): no se vuelven a sugerir solas
        removed: dict[int, dict[str, str]] = {}
        for r in self.db.query("SELECT deck_id, card_name, MAX(created_at) AS at FROM changes WHERE direction = 'out' GROUP BY deck_id, card_name"):
            removed.setdefault(r["deck_id"], {})[r["card_name"]] = r["at"] or ""
        # Precons por comandante: EDHREC infla sus cartas (casi todos los mazos de ese comandante son el precon)
        precon_by_cmd: dict[str, set[str]] = {}
        precon_first: dict[str, dict] = {}  # una lista con cantidades por comandante (para corregir promedios)
        for r in self.db.query("SELECT commanders, cards FROM precon_lists"):
            try:
                cmds, pc = json.loads(r["commanders"] or "[]"), json.loads(r["cards"] or "{}")
            except (TypeError, ValueError):
                continue
            for c in cmds:
                precon_by_cmd.setdefault(c.split(" // ")[0].lower(), set()).update(pc)
                precon_first.setdefault(c.split(" // ")[0].lower(), pc)
        mechs: dict[int, set[str]] = {}
        for r in self.db.query("SELECT deck_id, mechanic FROM deck_mechanics"):
            mechs.setdefault(r["deck_id"], set()).add(r["mechanic"])
        objs = []
        for d in decks:
            if not d["commander_list"]:
                continue
            level = d["bracket_override"] or extra.get(d["id"], {}).get("bracket", 2)
            slug = slugify(d["commander_list"][0])
            themes = [{"theme": t, "name": theme_names.get((slug, t), t), "cards": theme_cards.get((slug, t), {})}
                      for t in sorted(deck_themes.get(d["id"], []))]
            # Rango de cada función: del menor al mayor entre el promedio general y el de cada estrategia (como la web)
            general = meta.get(slug, {}).get("role_avgs", {})
            t_avgs = theme_avgs.get(slug, [])
            # Comandante de precon: sacar del promedio la parte de mazos que son el precon casi igual
            pc = precon_first.get(d["commander_list"][0].split(" // ")[0].lower())
            if pc:
                from . import precon_adjust
                nonland = [n for n in pc if cards.get(n) and not cards[n].get("is_land")]
                sh = precon_adjust.share(nonland, {n: (edhrec.get(slug, {}).get(n) or {}).get("inclusion", 0) for n in nonland})
                if sh:
                    pcnt = {k: sum(q for n, q in pc.items() if k in analysis.card_roles(cards.get(n))) for k in ROLE_TAGS}
                    general = precon_adjust.adjust(general, sh, pcnt)
                    t_avgs = [precon_adjust.adjust(t, sh, pcnt) for t in t_avgs]
            sources = [general] + t_avgs
            ranges = {}
            for r in ROLE_TAGS:
                vals = [o[r] for o in sources if isinstance(o.get(r), (int, float))]
                if vals:
                    ranges[r] = {"lo": min(vals), "hi": max(vals), "typ": general.get(r, vals[0])}
            cmd_tags: set[str] = set()
            for c in d["commander_list"]:
                cmd_tags |= card_tags(cards.get(c))
            # Perfil de estrategia: motor de robo baja el mínimo de Robo; motor de maná suma ramp (en el motor)
            prof = deck_profile.read(d.get("profile"), [(cards.get(c) or {}).get("oracle_text") for c in d["commander_list"]])
            if prof["draw"]["on"] and "robo" in ranges:
                ranges["robo"] = {**ranges["robo"], "lo": max(0, ranges["robo"]["lo"] - prof["draw"]["robo_less"])}
            deck_profile.apply_roles(ranges, prof)
            plan = plan_mod.read(d.get("plan"))
            tribe: set[str] = set()
            for c in d["commander_list"]:
                txt = (cards.get(c) or {}).get("oracle_text") or ""
                tribe |= set(re.findall(r"\b(?:another|other) ([A-Z][a-z]+) (?:creatures? )?you control", txt))
                tribe |= set(re.findall(r"\b([A-Z][a-z]+) (?:creature )?spells you cast", txt))
                for pl in re.findall(r"\b(?:untapped |other )?([A-Z][a-z]+(?:ves|oes|s)) you control", txt):
                    tribe.add(pl[:-3] + "f" if pl.endswith("ves") else pl[:-2] if pl.endswith("oes") else pl[:-1])
            cmd_text = " ".join(((cards.get(c) or {}).get("oracle_text") or "") for c in d["commander_list"]).lower()
            name_lands = bool(re.search(r"differently named lands|lands? with different names", cmd_text))
            landfall = bool(re.search(r"\blandfall\b|whenever a land (?:you control )?enters", cmd_text)) \
                or any("landfall" in t["name"].lower() for t in themes) or "tierras" in mechs.get(d["id"], set())
            tribe -= {"Creature", "Legendary", "Artifact", "Enchantment", "Instant", "Sorcery", "Noncreature", "Land",
                      "Permanent", "Token", "Planeswalker"}
            s_tags = strategy_tags([t["name"] for t in themes], d.get("strategy_note"))
            d_kept = set(kept.get(d["id"], set()))
            if plan:   # el plan manda sobre las estrategias de EDHREC; sus piezas protegidas no salen
                s_tags = plan_mod.strategy_tags(plan, mechs.get(d["id"], set())) or s_tags
                d_kept |= {n for n in plan["protected"] if n in d["main"]}
            objs.append(Deck(id=d["id"], name=d["name"], tier=d["tier"], commanders=d["commander_list"],
                             identity=d["color_identity"], cards=d["main"],
                             slug=slug, bracket=d.get("target_bracket") or level, themes=themes, ranges=ranges,
                             strategy_tags=s_tags, plan=plan, mechanics=mechs.get(d["id"], set()),
                             tribe=tribe, name_lands=name_lands, landfall=landfall, precon_echo=set().union(*[precon_by_cmd.get(c.split(" // ")[0].lower(), set()) for c in d["commander_list"]]),
                             removed={n: at for n, at in removed.get(d["id"], {}).items() if n not in d["main"]},
                             commander_tags=cmd_tags, kept=d_kept,
                             ramp_bonus=prof["mana"]["ramp_equiv"] if prof["mana"]["on"] else 0,
                             priority=d.get("priority"), role=d.get("role") or "donante", max_usd=d.get("max_card_usd"),
                             combos_almost=extra.get(d["id"], {}).get("almost", [])))
        rej = self.db.query("SELECT card_name, out_name, category FROM direct_rejects WHERE user_id = ?", [uid])
        cats: dict[str, int] = {}
        for r in rej:
            if r.get("category"):
                cats[r["category"]] = cats.get(r["category"], 0) + 1
        return Engine(objs, Context(cards, edhrec, meta, inventory, prices, self.settings(), disliked,
                                    {(r["card_name"], r["out_name"]) for r in rej}, cats))

    def store_suggestions(self, suggestions: list[dict]) -> None:
        ts = now()
        today = ts[:10]
        existing = {(r["card_name"], r["deck_id"], r["out_name"]): r for r in self.db.query("SELECT * FROM suggestions")}
        seen = set()
        for s in suggestions:
            key = (s["card"], s["deck_id"], (s["out"] or {}).get("name") or "")
            seen.add(key)
            old = existing.get(key)
            status, reason, snooze = "nueva", None, None
            if old:
                keep = (old["status"] == "descartada" and old["fingerprint"] == s["fingerprint"]) or \
                       (old["status"] == "pospuesta" and (old["snooze_until"] or "") > today) or \
                       old["status"] == "aplicada"
                if keep:
                    status, reason, snooze = old["status"], old["status_reason"], old["snooze_until"]
                self.db.execute("UPDATE suggestions SET gain=?, detail=?, fingerprint=?, status=?, status_reason=?, "
                                "snooze_until=?, updated_at=? WHERE id=?",
                                [s["gain"], json.dumps(s, ensure_ascii=False), s["fingerprint"], status, reason,
                                 snooze, ts, old["id"]])
            else:
                self.db.execute("INSERT INTO suggestions (card_name, deck_id, out_name, gain, detail, fingerprint, "
                                "status, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                                [key[0], key[1], key[2], s["gain"], json.dumps(s, ensure_ascii=False),
                                 s["fingerprint"], "nueva", ts, ts])
        for key, old in existing.items():
            if key not in seen and old["status"] in ("nueva", "pospuesta"):
                self.db.execute("UPDATE suggestions SET status='vencida', updated_at=? WHERE id=?", [ts, old["id"]])

    def store_insights(self, engine: Engine, decks: list[dict], members: dict[str, set[str]]) -> None:
        from . import insights
        owned: dict[str, list[str]] = {}
        for d in engine.decks:
            for n in d.cards:
                owned.setdefault(n, []).append(d.name)
        brackets = {r["deck_id"]: json.loads(r["criteria"]) for r in self.db.query("SELECT deck_id, criteria FROM bracket")}
        ts = now()
        rows = []
        for d in engine.decks:
            cut = insights.cuts(engine, d)
            rows.append((d.id, "cuts", json.dumps(cut, ensure_ascii=False), ts))
            rows.append((d.id, "picks", json.dumps(insights.picks(engine, d), ensure_ascii=False), ts))
            plan = insights.bracket_plan(engine, d, brackets.get(d.id, {}), members, owned)
            rows.append((d.id, "bracket_plan", json.dumps(plan, ensure_ascii=False), ts))
            rows.append((d.id, "themes", json.dumps(self.theme_match(d), ensure_ascii=False), ts))
        self.db.upsert("deck_insights", ["deck_id", "kind", "data", "computed_at"], rows, conflict="deck_id,kind")

    def sync_salt(self) -> None:
        """Sal de EDHREC (votación anual): se actualiza una vez por semana."""
        last = self.db.query("SELECT MAX(updated_at) AS t, COUNT(*) AS n FROM card_salt")
        week_ago = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
        if last and last[0]["t"] and last[0]["t"] > week_ago and last[0]["n"] >= 500:
            return
        try:
            salt = self.src.edhrec_salt()
        except Exception as e:  # noqa: BLE001
            self.say(f"Sal de EDHREC no respondió ({e})")
            return
        if salt:
            ts = now()
            self.write_diff("card_salt", ["card_name"], ["salt", "updated_at"], [(n, v, ts) for n, v in salt.items()],
                            close=self.close_stats, delete=False)
            # marca la semana aunque no cambie nada
            self.db.execute("UPDATE card_salt SET updated_at = ? WHERE card_name = (SELECT card_name FROM card_salt LIMIT 1)", [ts])
            self.say(f"Sal EDHREC: {len(salt)} cartas")

    def sync_wishlist_base(self) -> None:
        """Fija el precio base de las cartas de Compras que aún no lo tienen (para avisar si baja)."""
        self.db.execute("UPDATE wishlist SET base_usd = (SELECT usd FROM prices p WHERE p.card_name = wishlist.card_name) "
                        "WHERE base_usd IS NULL")

    def theme_match(self, deck) -> list[dict]:
        """Parecido del mazo con cada estrategia: cuántas de sus cartas características (las que se juegan
        al menos 15 puntos más que en el comandante en general) ya están en el mazo."""
        general = {r["card_name"]: r["inclusion"] for r in
                   self.db.query("SELECT card_name, inclusion FROM edhrec_cards WHERE slug = ?", [deck.slug])}
        out = []
        for t in self.db.query("SELECT theme, name, num_decks FROM edhrec_themes WHERE slug = ? AND fetched_at IS NOT NULL "
                               "ORDER BY num_decks DESC", [deck.slug]):
            rows = self.db.query("SELECT card_name, inclusion FROM edhrec_theme_cards WHERE slug = ? AND theme = ?",
                                 [deck.slug, t["theme"]])
            key = [r["card_name"] for r in rows
                   if r["inclusion"] >= 30 and r["inclusion"] - general.get(r["card_name"], 0) >= 15
                   and r["card_name"] not in BASIC_LANDS][:40]
            have = [n for n in key if n in deck.cards]
            out.append({"theme": t["theme"], "name": t["name"], "num_decks": t["num_decks"], "key": len(key),
                        "have": len(have), "match": round(100 * len(have) / len(key)) if key else None,
                        "cards": have[:12]})
        out.sort(key=lambda x: (-x["have"], -(x["match"] or 0)))
        return out

    # --- orquestación ----------------------------------------------------------
    def run(self) -> bool:
        run = self.db.query("INSERT INTO job_runs (started_at) VALUES (?) RETURNING id", [now()])
        run_id = run[0]["id"] if run else None
        ok = True
        try:
            decks = self.load_decks()
            self.say(f"Mazos: {len(decks)}")
            self.sync_cards(decks)
            members = self.sync_roles()
            self.sync_edhrec(decks, members)
            self.sync_themes(decks)
            self.sync_prices()
            self.sync_salt()
            self.sync_wishlist_base()
            extra = self.sync_combos_and_bracket(decks, members)
            self.sync_extra_cards(members)
            self.sync_basics(decks)
            try:
                self.sync_mechanics(decks)
            except Exception as e:  # noqa: BLE001
                self.say(f"Mecánicas: {e}")
            try:
                self.sync_precons(decks)
            except Exception as e:  # noqa: BLE001 — los precons no deben frenar el job
                self.say(f"Precons: {e}")
            # Un motor por persona: las cartas solo se mueven entre mazos de la misma persona.
            suggestions = []
            for uid in sorted({d.get("user_id") or 1 for d in decks}):
                engine = self.build_engine(decks, extra, uid)
                mine = engine.suggest()
                suggestions += mine
                self.store_insights(engine, decks, members)
                self.store_redistribution(uid, engine.redistribution())
                self.store_filtered(engine)
                self.say(f"Sugerencias persona {uid}: {len(mine)}")
                for line in getattr(engine, "land_log", [])[:40]:
                    print(f"  tierra · {line}")
            self.store_suggestions(suggestions)
            self.say(f"Sugerencias: {len(suggestions)}")
        except Exception:  # noqa: BLE001
            ok = False
            self.say(traceback.format_exc())
        if run_id is not None:
            if hasattr(self.db, "rows_written"):
                self.say(f"Filas D1 en esta corrida: {self.db.rows_written} escritas · {self.db.rows_read} leídas")
            self.db.execute("UPDATE job_runs SET finished_at=?, ok=?, log=? WHERE id=?",
                            [now(), int(ok), "\n".join(self.messages)[-20000:], run_id])
        return ok
