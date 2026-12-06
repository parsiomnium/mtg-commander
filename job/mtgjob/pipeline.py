"""Job diario: descarga datos, calcula bracket y sugerencias, y escribe todo en la base."""
from __future__ import annotations

import datetime as dt
import json
import traceback

from . import analysis
from .config import BRACKET_TAGS, DEFAULT_SETTINGS, ROLE_TAGS
from .db import Database
from .decklist import BASIC_LANDS, slugify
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

    def edhrec_commander(self, slug):
        from .sources import edhrec
        return edhrec.fetch_commander(slug)

    def edhrec_average(self, slug):
        from .sources import edhrec
        return edhrec.fetch_average_deck(slug)

    def ck_prices(self):
        from .sources import prices
        return prices.card_kingdom()

    def fx(self):
        from .sources import prices
        return prices.dolar_observado()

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

    def say(self, msg: str) -> None:
        self.messages.append(msg)
        self.log(msg)

    # --- lectura -------------------------------------------------------------
    def load_decks(self) -> list[dict]:
        decks = self.db.query("SELECT * FROM decks ORDER BY id")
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
        for name, card in rows.items():
            self.db.execute("UPDATE deck_cards SET oracle_id = ? WHERE name = ? AND oracle_id IS NULL",
                            [card["oracle_id"], name])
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
        todo = sorted(n for n in names - BASIC_LANDS if n not in known or known[n].get("oracle_text") is None)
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
                "is_land", "game_changer", "legal_commander", "image_url", "scryfall_uri", "oracle_text", "updated_at"]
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
        members["game_changers"] = self.src.search_names("is:gamechanger")
        self.apply_roles(members)
        return members

    def apply_roles(self, members: dict[str, set[str]]) -> None:
        for card in self.db.query("SELECT oracle_id, name, roles FROM cards"):
            roles = json.dumps(sorted(r for r in ROLE_TAGS if card["name"] in members[r]))
            if roles != card["roles"]:
                self.db.execute("UPDATE cards SET roles = ? WHERE oracle_id = ?", [roles, card["oracle_id"]])

    def sync_extra_cards(self, members: dict[str, set[str]]) -> None:
        """Cartas de EDHREC que la web muestra con imagen y texto: las más jugadas, Game Changers, tutores y turnos extra."""
        names: set[str] = set()
        interesting = members.get("game_changers", set()) | members.get("tutores", set()) | members.get("turnos_extra", set())
        for slug in {r["slug"] for r in self.db.query("SELECT slug FROM edhrec_commander")}:
            rows = self.db.query("SELECT card_name FROM edhrec_cards WHERE slug = ? ORDER BY inclusion DESC", [slug])
            names |= {r["card_name"] for r in rows[:60]}
            names |= {r["card_name"] for r in rows if r["card_name"] in interesting}
        self.fetch_missing(names)
        self.apply_roles(members)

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
            self.db.execute("DELETE FROM edhrec_cards WHERE slug = ?", [slug])
            self.db.upsert("edhrec_cards", ["slug", "card_name", "inclusion", "synergy", "num_decks", "potential_decks"],
                           [(slug, c["name"], c["inclusion"], c["synergy"], c["num_decks"], c["potential_decks"])
                            for c in page["cards"]])
            self.say(f"EDHREC {slug}: {len(page['cards'])} cartas, {page['num_decks']} mazos")

    def sync_prices(self) -> None:
        names = {r["card_name"] for r in self.db.query("SELECT DISTINCT card_name FROM edhrec_cards")}
        names |= {r["name"] for r in self.db.query("SELECT name FROM cards")}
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
        self.db.upsert("prices", ["card_name", "usd", "source", "updated_at"], rows, conflict="card_name")
        self.say(f"Precios Card Kingdom: {len(rows)} cartas")
        fx = self.src.fx()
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
            self.db.execute("DELETE FROM combos WHERE deck_id = ?", [d["id"]])
            rows = [(d["id"], c["id"], "incluido", json.dumps(c["cards"]), "[]", c["produces"]) for c in res["included"]]
            rows += [(d["id"], c["id"], "casi", json.dumps(c["cards"]), json.dumps(c["missing"]), c["produces"])
                     for c in res["almost"]]
            self.db.upsert("combos", ["deck_id", "combo_id", "kind", "cards", "missing", "produces"], rows,
                           conflict="deck_id,combo_id")
            deck_rows = [(n, q, cards.get(n)) for n, q in d["main"].items()] + \
                        [(n, 1, cards.get(n)) for n in d["commander_list"]]
            b = analysis.bracket(deck_rows, res["included"], {k: members.get(k, set()) for k in BRACKET_TAGS})
            self.db.upsert("bracket", ["deck_id", "computed", "criteria", "computed_at"],
                           [(d["id"], b["level"], json.dumps(b, ensure_ascii=False), now())], conflict="deck_id")
            out[d["id"]] = {"bracket": b["level"], "almost": res["almost"]}
        return out

    def build_engine(self, decks: list[dict], extra: dict[int, dict]) -> Engine:
        cards = self.card_rows()
        edhrec: dict[str, dict] = {}
        for r in self.db.query("SELECT slug, card_name, inclusion, synergy FROM edhrec_cards"):
            edhrec.setdefault(r["slug"], {})[r["card_name"]] = r
        meta = {r["slug"]: {"num_decks": r["num_decks"], "role_avgs": json.loads(r["role_avgs"])}
                for r in self.db.query("SELECT * FROM edhrec_commander")}
        inventory = {r["card_name"]: r for r in self.db.query("SELECT * FROM inventory")}
        prices = {r["card_name"]: {"usd": r["usd"], "source": r["source"]}
                  for r in self.db.query("SELECT * FROM prices")}
        objs = []
        for d in decks:
            if not d["commander_list"]:
                continue
            level = d["bracket_override"] or extra.get(d["id"], {}).get("bracket", 2)
            objs.append(Deck(id=d["id"], name=d["name"], tier=d["tier"], commanders=d["commander_list"],
                             identity=d["color_identity"], cards=d["main"],
                             slug=slugify(d["commander_list"][0]), bracket=level,
                             combos_almost=extra.get(d["id"], {}).get("almost", [])))
        return Engine(objs, Context(cards, edhrec, meta, inventory, prices, self.settings()))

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
            plan = insights.bracket_plan(engine, d, brackets.get(d.id, {}), members, owned)
            rows.append((d.id, "bracket_plan", json.dumps(plan, ensure_ascii=False), ts))
        self.db.upsert("deck_insights", ["deck_id", "kind", "data", "computed_at"], rows, conflict="deck_id,kind")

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
            self.sync_prices()
            extra = self.sync_combos_and_bracket(decks, members)
            self.sync_extra_cards(members)
            engine = self.build_engine(decks, extra)
            suggestions = engine.suggest()
            self.store_suggestions(suggestions)
            self.store_insights(engine, decks, members)
            self.say(f"Sugerencias: {len(suggestions)}")
        except Exception:  # noqa: BLE001
            ok = False
            self.say(traceback.format_exc())
        if run_id is not None:
            self.db.execute("UPDATE job_runs SET finished_at=?, ok=?, log=? WHERE id=?",
                            [now(), int(ok), "\n".join(self.messages)[-20000:], run_id])
        return ok
