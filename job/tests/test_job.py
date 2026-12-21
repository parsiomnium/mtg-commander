import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "job"))

from mtgjob import analysis  # noqa: E402
from mtgjob.db import LocalDB  # noqa: E402
from mtgjob.decklist import diff, normalize_name, parse, slugify  # noqa: E402
from mtgjob.pipeline import Pipeline  # noqa: E402
from mtgjob.seed import import_deck, seed  # noqa: E402
from mtgjob.sources import edhrec, prices, spellbook  # noqa: E402

from fakes import KWIA, LATHRIL, FakeSources  # noqa: E402

MIGRATIONS = ROOT / "db" / "migrations"
DECKS = ROOT / "data" / "decks"


def fresh_db():
    return LocalDB(":memory:", MIGRATIONS)


class DecklistTest(unittest.TestCase):
    def test_real_exports(self):
        expected = {
            "kwia-vigorbloom.txt": ("Kwia Vigorbloom", 100, 0),
            "lathril-blade-of-the-elves.txt": ("Lathril, Blade of the Elves", 100, 0),
            "oloro-ageless-ascetic.txt": ("Oloro, Ageless Ascetic", 100, 0),
            "sidisi-brood-tyrant.txt": ("Sidisi, Brood Tyrant", 82, 0),
            "the-scarab-god.txt": ("The Scarab God", 100, 6),
            "ingris-stingerquill.txt": ("Ingris Stingerquill", 110, 0),
            "aloy-savior-of-meridian.txt": ("Aloy, Savior of Meridian", 100, 0),
            "giada-font-of-hope.txt": ("Giada, Font of Hope", 100, 0),
            "captain-america-team-leader.txt": ("Captain America, Team Leader", 100, 0),
        }
        for f, (cmd, total, ignored) in expected.items():
            d = parse((DECKS / f).read_text())
            self.assertEqual(d.commanders, [cmd], f)
            self.assertEqual(d.total, total, f)
            self.assertEqual(sum(d.ignored.values()), ignored, f)

    def test_names_and_headers(self):
        self.assertEqual(normalize_name("Never/Return"), "Never // Return")
        self.assertEqual(normalize_name("Sol Ring (C21) 263 *F*"), "Sol Ring")
        d = parse("Commander\n1 Kwia Vigorbloom\n\nDeck\n1 Sol Ring\n10 Forest\n")
        self.assertEqual(d.commanders, ["Kwia Vigorbloom"])
        self.assertEqual(d.main, {"Sol Ring": 1, "Forest": 10})

    def test_diff(self):
        r = diff({"A": 1, "B": 1, "Forest": 10}, {"A": 1, "C": 1, "Forest": 9})
        self.assertEqual(r.added, {"C": 1})
        self.assertEqual(r.removed, {"B": 1, "Forest": 1})

    def test_slug(self):
        self.assertEqual(slugify("Lathril, Blade of the Elves"), "lathril-blade-of-the-elves")
        self.assertEqual(slugify("Haldir, Lórien Lieutenant"), "haldir-lorien-lieutenant")
        self.assertEqual(slugify("Never // Return"), "never")


class ParsersTest(unittest.TestCase):
    def test_edhrec(self):
        data = {"container": {"json_dict": {"cardlists": [{"header": "High Synergy", "cardviews": [
            {"name": "Cultivate", "num_decks": 128, "potential_decks": 312, "synergy": 0.06}]}]}},
            "num_decks_avg": 312}
        page = edhrec.parse_commander_page(data)
        self.assertEqual(page["num_decks"], 312)
        self.assertAlmostEqual(page["cards"][0]["inclusion"], 41.03, places=2)
        self.assertAlmostEqual(page["cards"][0]["synergy"], 6.0)
        avg = edhrec.parse_average_deck({"deck": ["1 Cultivate", "35 Forest"]})
        self.assertEqual(avg, {"Cultivate": 1, "Forest": 35})
        avg = edhrec.parse_average_deck({"deck": {"commander": ["Kwia Vigorbloom"], "cards": {
            "Sorcery": [["Cultivate", 1]], "Land": [["Forest", 9], ["Blossoming Sands", 1]]}}})
        self.assertEqual(avg, {"Cultivate": 1, "Forest": 9, "Blossoming Sands": 1})
        # Formato real de panels.taglinks
        themes = edhrec.parse_themes({"panels": {"piechart": {}, "taglinks": [
            {"count": 275, "slug": "tokens", "value": "Tokens"}, {"count": 648, "slug": "lifegain", "value": "Lifegain"}]}})
        self.assertEqual(themes[0], {"theme": "lifegain", "name": "Lifegain", "num_decks": 648})
        salt, more = edhrec.parse_salt({"container": {"json_dict": {"cardlists": [{"more": "top/salt--1.json", "cardviews": [
            {"name": "Stasis", "salt": 3.0530035335689045}]}]}}})
        self.assertEqual((salt, more), ({"Stasis": 3.053}, True))
        salt2, more2 = edhrec.parse_salt({"is_paginated": True, "more": "top/salt--2.json",
                                          "cardviews": [{"name": "Strip Mine", "salt": 1.5272277227722773}]})
        self.assertEqual((salt2, more2), ({"Strip Mine": 1.527}, True))
        page = edhrec.parse_commander_page({"cardlists": [{"tag": "newcards", "cardviews": [
            {"name": "Nueva", "num_decks": 3, "potential_decks": 100, "synergy": 0.1}]}]})
        self.assertTrue(page["cards"][0]["is_new"])

    def test_spellbook(self):
        res = {"results": {"included": [{"id": 1, "uses": [{"card": {"name": "A"}}, {"card": {"name": "B"}}],
                                          "produces": [{"feature": {"name": "Infinite mana"}}]}],
                           "almost_included": [{"id": 2, "uses": [{"card": {"name": "A"}}, {"card": {"name": "C"}}],
                                                "produces": []}]}}
        out = spellbook.parse(res, {"A", "B"})
        self.assertEqual(out["included"][0]["cards"], ["A", "B"])
        self.assertEqual(out["almost"][0]["missing"], ["C"])

    def test_prices(self):
        ck = prices.parse_ck({"data": [
            {"name": "Sol Ring", "is_foil": "false", "price_retail": "1.99", "qty_retail": 5},
            {"name": "Sol Ring", "is_foil": "false", "price_retail": "0.99", "qty_retail": 0},
            {"name": "Sol Ring", "is_foil": "true", "price_retail": "3.50", "qty_retail": 9},
            # Cloud: la única no foil es una variante cara; la foil del kit es mucho más barata y se compra en EX
            {"name": "Cloud", "is_foil": "false", "price_retail": "27.99", "qty_retail": 2,
             "condition_values": {"nm_price": "27.99", "nm_qty": 2, "ex_price": "23.79", "ex_qty": 0}},
            {"name": "Cloud", "is_foil": "true", "price_retail": "1.99", "qty_retail": 8,
             "condition_values": {"nm_price": "1.99", "nm_qty": 0, "ex_price": "1.59", "ex_qty": 8}},
        ]})
        self.assertEqual(ck["Sol Ring"], 1.99)  # prefiere la impresión con stock
        self.assertEqual(ck["Cloud"], 1.59)  # la más barata con stock, aunque sea foil y en EX
        self.assertEqual(prices.parse_fx({"serie": [{"fecha": "2026-12-05T03:00:00.000Z", "valor": 940.5}]}),
                         ("2026-12-05", 940.5))


class AnalysisTest(unittest.TestCase):
    def test_pips_and_curve(self):
        self.assertEqual(analysis.pips("{2}{G}{G/W}"), {"G": 1.5, "W": 0.5})
        c = analysis.curve([("A", 1, {"cmc": 2, "is_land": 0}), ("B", 2, {"cmc": 9, "is_land": 0}),
                            ("L", 30, {"cmc": 0, "is_land": 1})])
        self.assertEqual(c["buckets"][2], 1)
        self.assertEqual(c["buckets"][7], 2)
        self.assertEqual(c["spells"], 3)

    def test_bracket(self):
        cards = [("Demonic Tutor", 1, {"game_changer": 1, "roles": '["tutores"]'}), ("X", 1, {"game_changer": 0})]
        b = analysis.bracket(cards, [], {})
        self.assertEqual(b["level"], 3)
        self.assertEqual(b["name"], "Clash")
        # 14-12-2026: combo de 2 cartas sube a High-Power en cualquier turno
        b2 = analysis.bracket([("X", 1, {"game_changer": 0})], [{"cards": ["X", "Y"]}], {})
        self.assertEqual(b2["level"], 4)
        self.assertEqual(analysis.bracket([("X", 1, {})], [], {})["level"], 2)
        # Maná rápido permanente: no cabe en Clash
        self.assertEqual(analysis.bracket([("Ancient Tomb", 1, {"game_changer": 1})], [], {})["level"], 4)
        # Desbaneadas: Game Changer aunque Scryfall aún no lo marque; Sol Ring nunca
        self.assertEqual(analysis.bracket([("Griselbrand", 1, {"game_changer": 0})], [], {})["level"], 3)
        self.assertEqual(analysis.bracket([("Sol Ring", 1, {"game_changer": 1})], [], {})["level"], 2)
        self.assertEqual(analysis.bracket([("Consecrated Sphinx", 1, {"game_changer": 1})], [], {})["level"], 2)
        seven = [(f"G{i}", 1, {"game_changer": 1}) for i in range(7)]
        self.assertEqual(analysis.bracket(seven, [], {})["level"], 5)


class PipelineTest(unittest.TestCase):
    def setUp(self):
        self.db = fresh_db()
        import_deck(self.db, KWIA, tier="principal")
        import_deck(self.db, LATHRIL, tier="secundario")
        self.pipe = Pipeline(self.db, FakeSources(), log=lambda m: None)

    def suggestions(self):
        rows = self.db.query("SELECT * FROM suggestions ORDER BY gain DESC")
        for r in rows:
            r["detail"] = json.loads(r["detail"])
        return rows

    def test_full_run(self):
        self.assertTrue(self.pipe.run(), "\n".join(self.pipe.messages))
        kwia = self.db.query("SELECT * FROM decks WHERE slug='kwia-vigorbloom'")[0]
        self.assertEqual(kwia["color_identity"], "WG")
        lathril = self.db.query("SELECT * FROM decks WHERE slug='lathril-blade-of-the-elves'")[0]
        self.assertEqual(self.db.query("SELECT computed FROM bracket WHERE deck_id=?", [lathril["id"]])[0]["computed"], 3)
        self.assertEqual(self.db.query("SELECT clp_per_usd FROM fx_rates")[0]["clp_per_usd"], 940.5)
        price = self.db.query("SELECT * FROM prices WHERE card_name='Cultivate'")[0]
        self.assertEqual((price["usd"], price["source"]), (0.79, "cardkingdom"))

        sugg = self.suggestions()
        by_card = {(s["card_name"], s["deck_id"]): s for s in sugg}
        s = by_card[("Cultivate", kwia["id"])]
        d = s["detail"]
        # Kwia tiene 2 de ramp; el mazo promedio, 3 -> déficit 1/3.
        self.assertAlmostEqual(d["in"]["deficit"]["value"], 0.333, places=3)
        # La que sale es la que deja la mayor ganancia, y el cambio no deja ninguna función más fuera de rango.
        self.assertTrue(d["out"]["name"])
        self.assertEqual(d["balance"]["worse"], [])
        self.assertAlmostEqual(d["gain"], round(d["weight"] * (d["in"]["core"] - d["out"]["terms"]["core"] + d["balance"]["value"]), 2), places=2)
        self.assertTrue(d["explain"]["in"])
        self.assertLessEqual(len(d["alternatives"]), 4)
        self.assertEqual(d["source"]["status"], "preguntar")
        donor = d["donors"][0]
        self.assertEqual(donor["deck"], "Lathril, Blade of the Elves")
        # Lathril es donante: puede ceder aunque quede bajo el rango de Ramp (un donante no se defiende).
        self.assertTrue(donor["allowed"])
        self.assertTrue(any("Ramp" in t for t in donor["balance_text"]))
        self.assertAlmostEqual(donor["net"], round(d["gain"] - donor["loss"] + donor["back"] + donor["balance"], 2), places=2)
        # Demonic Tutor es negro: nunca se sugiere para Kwia (verde-blanco).
        self.assertNotIn(("Demonic Tutor", kwia["id"]), by_card)
        # Mover entre cualquier par de mazos: solo se permite con ganancia neta.
        for s in sugg:
            if s["deck_id"] == lathril["id"]:
                for donor in s["detail"]["donors"]:
                    if donor["allowed"]:
                        self.assertGreaterEqual(donor["net"], 1)

    def test_themes_and_dislikes(self):
        kwia = self.db.query("SELECT * FROM decks WHERE slug='kwia-vigorbloom'")[0]
        self.db.execute("INSERT INTO deck_themes (deck_id, theme) VALUES (?, 'lifegain')", [kwia["id"]])
        self.db.execute("INSERT INTO card_prefs (card_name, pref, created_at) VALUES ('Beast Within', 'no_me_gusta', 'x')")
        self.assertTrue(self.pipe.run(), "\n".join(self.pipe.messages))
        themes = self.db.query("SELECT * FROM edhrec_themes WHERE slug='kwia-vigorbloom' ORDER BY num_decks DESC")
        self.assertEqual([t["theme"] for t in themes], ["lifegain", "tokens"])
        # Tokens tiene 3 mazos: no se baja (mínimo 10).
        self.assertNotIn(("theme", "kwia-vigorbloom", "tokens"), self.pipe.src.calls)
        self.assertIsNotNone(themes[0]["fetched_at"])
        match = json.loads(self.db.query("SELECT data FROM deck_insights WHERE deck_id=? AND kind='themes'", [kwia["id"]])[0]["data"])
        # Cartas características de Lifegain: Drawbridge (70 vs 20) y Horn (50 vs 8); Cultivate no (45 vs 41). Kwia tiene las dos.
        self.assertEqual((match[0]["theme"], match[0]["key"], match[0]["have"], match[0]["match"]), ("lifegain", 2, 2, 100))
        sugg = self.suggestions()
        self.assertFalse(any(s["card_name"] == "Beast Within" for s in sugg))
        cult = next(s for s in sugg if s["card_name"] == "Cultivate" and s["deck_id"] == kwia["id"])
        self.assertEqual(cult["detail"]["themes"][0]["inclusion"], 45)
        # Mazo promedio de la estrategia: 1 de ramp (Cultivate) y 1 de robo (Horn of Greed).
        ra = json.loads(themes[0]["role_avgs"])
        self.assertEqual((ra["ramp"], ra["robo"]), (1, 1))
        # Cartas nuevas: se guardan aunque tengan poca inclusión.
        new = self.db.query("SELECT card_name FROM edhrec_theme_cards WHERE is_new = 1")
        self.assertEqual([r["card_name"] for r in new], ["Rampant Growth"])
        self.assertEqual(self.db.query("SELECT salt FROM card_salt WHERE card_name='Demonic Tutor'")[0]["salt"], 1.9)

    def test_spellbook_parse_real_shape(self):
        from mtgjob.sources import spellbook
        v = {"id": "4740-5089", "description": "Activate Karn.\nRepeat step 3.", "easyPrerequisites": "",
             "notablePrerequisites": "Your life total is at least 51.", "manaNeeded": "{W}", "popularity": 10164,
             "uses": [{"card": {"name": "Karn, the Great Creator"}, "zoneLocations": ["B"]},
                      {"card": {"name": "Aetherflux Reservoir"}, "zoneLocations": ["B"]}],
             "requires": [{"template": {"name": "A way to give lifelink"}}],
             "produces": [{"feature": {"name": "Infinite damage"}, "quantity": 1}]}
        out = spellbook.parse({"results": {"included": [], "almostIncluded": [v]}}, {"Aetherflux Reservoir"})
        c = out["almost"][0]
        self.assertEqual(c["missing"], ["Karn, the Great Creator"])
        self.assertEqual(c["description"], "Activate Karn.\nRepeat step 3.")
        self.assertEqual(c["prereq"], "Your life total is at least 51.")
        self.assertEqual(c["uses"][0], {"name": "Karn, the Great Creator", "zones": ["B"]})
        self.assertEqual((c["requires"], c["mana_needed"], c["produces"]), (["A way to give lifelink"], "{W}", "Infinite damage"))

    def test_profiles_do_not_mix(self):
        self.db.execute("INSERT INTO users (id, slug, name, created_at) VALUES (2, 'amigo', 'Amigo', 'x')")
        decks = self.db.query("SELECT id FROM decks ORDER BY id")
        friend = decks[-1]["id"]
        self.db.execute("UPDATE decks SET user_id = 2 WHERE id = ?", [friend])
        self.assertTrue(self.pipe.run(), "\n".join(self.pipe.messages))
        owner = {d["id"]: d["user_id"] for d in self.db.query("SELECT id, user_id FROM decks")}
        for s in self.suggestions():
            for donor in s["detail"].get("donors", []):
                self.assertEqual(owner[donor["deck_id"]], owner[s["deck_id"]], "una carta no puede venir del mazo de otra persona")

    def test_second_run_writes_only_changes(self):
        self.assertTrue(self.pipe.run())
        self.pipe.messages.clear()
        self.assertTrue(self.pipe.run(), "\n".join(self.pipe.messages))
        log = "\n".join(self.pipe.messages)
        self.assertIn("(0 cambios)", log)
        self.assertIn("(0 cambiaron)", log)

    def test_insights(self):
        self.assertTrue(self.pipe.run(), "\n".join(self.pipe.messages))
        kwia = self.db.query("SELECT id FROM decks WHERE slug='kwia-vigorbloom'")[0]["id"]
        rows = {r["kind"]: json.loads(r["data"]) for r in self.db.query("SELECT * FROM deck_insights WHERE deck_id=?", [kwia])}
        # Kwia de prueba tiene 101 cartas: sobra 1 y se recomienda exactamente una.
        self.assertEqual(rows["cuts"]["excess"], 1)
        cuts = rows["cuts"]
        self.assertEqual(sum(c["recommended"] for c in cuts["candidates"]) + cuts["tie_slots"], 1)
        plan = rows["bracket_plan"]
        self.assertEqual(plan["official"], 2)
        self.assertIn("3", plan["targets"])
        self.assertEqual(plan["targets"]["3"]["gc_slots"], 3)
        lathril = self.db.query("SELECT id FROM decks WHERE slug='lathril-blade-of-the-elves'")[0]["id"]
        lp = json.loads(self.db.query("SELECT data FROM deck_insights WHERE deck_id=? AND kind='bracket_plan'", [lathril])[0]["data"])
        self.assertEqual(lp["targets"]["2"]["remove"]["game_changers"], ["Demonic Tutor"])
        self.assertIsNone(json.loads(self.db.query("SELECT data FROM deck_insights WHERE deck_id=? AND kind='cuts'", [lathril])[0]["data"]))
        self.assertTrue(self.db.query("SELECT oracle_text FROM cards WHERE name='Cultivate'")[0]["oracle_text"])

    def test_cuts_tie_is_not_resolved_alphabetically(self):
        from mtgjob.engine import Context, Deck, Engine
        from mtgjob.insights import cuts
        cards = {n: {"name": n, "is_land": 0, "roles": "[]", "color_identity": "B", "legal_commander": 1}
                 for n in ["A", "B", "C", "D"]}
        ctx = Context(cards, {"x": {"A": {"inclusion": 50, "synergy": 0}}}, {"x": {"num_decks": 100, "role_avgs": {}}},
                      {}, {}, {"weight_inclusion": .5, "weight_synergy": .5, "weight_deficit": 20,
                               "tier_weight_principal": 3, "tier_weight_secundario": 1, "min_gain": 5})
        deck = Deck(1, "X", "principal", ["Cmd"], "B", {"A": 1, "B": 1, "C": 1, "D": 1, "Swamp": 96}, slug="x")
        r = cuts(Engine([deck], ctx), deck)  # 101 cartas: sobra 1 y B, C, D empatan en 0
        self.assertEqual(r["excess"], 1)
        self.assertEqual(r["recommended"], 0)
        self.assertEqual(r["tied"], 3)
        self.assertEqual(r["tie_slots"], 1)

    def test_no_surplus_and_keeps(self):
        """Una carta de una función que ya sobra no se sugiere; una carta marcada como propia nunca sale."""
        from mtgjob.engine import Context, Deck, Engine
        from mtgjob.insights import cuts, picks
        def c(n, roles, text=""):
            return {"name": n, "is_land": 0, "roles": json.dumps(roles), "color_identity": "G", "legal_commander": 1, "oracle_text": text}
        cards = {"Ramp1": c("Ramp1", ["ramp"]), "Ramp2": c("Ramp2", ["ramp"]), "Ramp3": c("Ramp3", ["ramp"]),
                 "Draw1": c("Draw1", ["robo"]), "Vanilla": c("Vanilla", []),
                 "Soul": c("Soul", [], "Whenever another creature enters, you gain 1 life."),
                 "NewRamp": c("NewRamp", ["ramp"]), "NewDraw": c("NewDraw", ["robo"]),
                 "Kwia": c("Kwia", [], "Whenever you gain life, create a token.")}
        edh = {"k": {"NewRamp": {"inclusion": 90, "synergy": 10}, "NewDraw": {"inclusion": 40, "synergy": 5},
                     "Ramp1": {"inclusion": 30, "synergy": 0}, "Ramp2": {"inclusion": 30, "synergy": 0},
                     "Ramp3": {"inclusion": 30, "synergy": 0}, "Draw1": {"inclusion": 50, "synergy": 0}}}
        settings = {"weight_inclusion": .5, "weight_synergy": .5, "weight_deficit": 20, "tier_weight_principal": 3,
                    "tier_weight_secundario": 1, "min_gain": 1}
        ctx = Context(cards, edh, {"k": {"num_decks": 100, "role_avgs": {"ramp": 2, "robo": 2}}},
                      {"NewRamp": {"known": 1, "free_qty": 1}, "NewDraw": {"known": 1, "free_qty": 1}}, {}, settings)
        deck = Deck(1, "Kwia", "principal", ["Kwia"], "G",
                    {"Ramp1": 1, "Ramp2": 1, "Ramp3": 1, "Draw1": 1, "Vanilla": 1, "Soul": 1, "Forest": 94}, slug="k",
                    ranges={"ramp": {"lo": 2, "hi": 2, "typ": 2}, "robo": {"lo": 2, "hi": 3, "typ": 2}},
                    commander_tags={"lifegain_payoff", "tokens"}, kept={"Vanilla"})
        eng = Engine([deck], ctx)
        got = {s["card"]: s for s in eng.suggest()}
        # Ramp sobra (3 de máx. 2): NewRamp solo puede entrar sacando otra de ramp, nunca sumando más ramp.
        if "NewRamp" in got:
            self.assertIn(got["NewRamp"]["out"]["name"], {"Ramp1", "Ramp2", "Ramp3"})
        # Robo falta (1 de mín. 2): NewDraw entra y no sale la propia (Vanilla) ni la que activa a Kwia sin motivo.
        self.assertIn("NewDraw", got)
        self.assertNotEqual(got["NewDraw"]["out"]["name"], "Vanilla")
        self.assertNotEqual(got["NewDraw"]["out"]["name"], "Draw1")
        deck.cards["Extra"] = 1; cards["Extra"] = c("Extra", [])  # 101 cartas
        eng = Engine([deck], ctx)
        r = cuts(eng, deck)
        self.assertNotIn("Vanilla", [x["name"] for x in r["candidates"]])
        p = {x["name"]: x for x in picks(eng, deck)["cards"]}
        self.assertEqual(p["Soul"]["verdict"], "justificada")          # activa a Kwia (ganar vida)
        self.assertIn("comandante", p["Soul"]["reasons"])
        self.assertEqual(p["Vanilla"]["verdict"], "propia")
        self.assertEqual(p["Extra"]["verdict"], "sin_razon")

    def test_lote_from_file(self):
        import tempfile, json as _j
        from mtgjob.lotes import import_dir
        self.pipe.run()
        known = next(n for n, c in self.pipe.card_rows().items() if not c.get("is_land"))
        with tempfile.TemporaryDirectory() as d:
            Path(d, "lote-001.json").write_text(_j.dumps({"user": "jaz", "label": "Lote 1", "photos": 2, "items": [
                {"photo": 1, "raw": known, "name": known, "quantity": 2},
                {"photo": 1, "raw": "Carta Inventada", "name": "Carta Inventada Que No Existe"},
                {"photo": 2, "raw": None, "status": "no", "note": "No se lee"},
                {"photo": 2, "raw": "Crítica fulminante", "lang": "es"},
                {"photo": 2, "raw": "Nombre Raro", "lang": "es"}]}))
            self.assertEqual(import_dir(self.pipe, d), 1)
            self.assertEqual(import_dir(self.pipe, d), 0)  # no se carga dos veces
        items = self.db.query("SELECT card_name, status, quantity FROM import_items ORDER BY pos")
        self.assertEqual([i["status"] for i in items], ["ok", "duda", "no", "duda", "duda"])
        self.assertEqual(items[3]["card_name"], "Terminal Criticism")  # resuelta; «duda» solo porque la carta falsa no existe en las pruebas
        self.assertEqual(items[0]["quantity"], 2)
        # Crear el lote no toca la colección: se agrega desde la web
        self.assertFalse(self.db.query("SELECT 1 FROM inventory WHERE card_name = ?", [known]))

    def test_compras_estado(self):
        from mtgjob.compras import set_status
        self.pipe.run()
        self.db.execute("INSERT INTO wishlist (user_id, card_name, deck_id, note, created_at) VALUES (1, 'Cultivate', NULL, NULL, 't')")
        res = set_status(self.pipe, "jaz", "comprada", ["cultivate", "Rampant Growth", "Carta Que No Existe", "Crítica fulminante", ""])
        self.assertTrue(res[0].startswith("✓ Cultivate"))
        self.assertTrue(res[1].startswith("+ Rampant Growth"))
        self.assertTrue(res[2].startswith("✗"))
        rows = {r["card_name"]: r["status"] for r in self.db.query("SELECT card_name, status FROM wishlist")}
        self.assertEqual(rows, {"Cultivate": "comprada", "Rampant Growth": "comprada"})
        with self.assertRaises(SystemExit):
            set_status(self.pipe, "jaz", "inventado", ["Cultivate"])

    def test_inventory_changes_source(self):
        self.db.execute("INSERT INTO inventory (card_name, free_qty, known, source, updated_at) "
                        "VALUES ('Cultivate', 1, 1, 'respuesta', 'x')")
        self.assertTrue(self.pipe.run())
        kwia_id = self.db.query("SELECT id FROM decks WHERE slug='kwia-vigorbloom'")[0]["id"]
        s = [r for r in self.suggestions() if r["card_name"] == "Cultivate" and r["deck_id"] == kwia_id][0]
        self.assertEqual(s["detail"]["source"], {"status": "copia_libre", "free_qty": 1})

    def test_discarded_stays_discarded(self):
        self.assertTrue(self.pipe.run())
        first = self.suggestions()[0]
        self.db.execute("UPDATE suggestions SET status='descartada', status_reason='no me gusta' WHERE id=?", [first["id"]])
        self.assertTrue(self.pipe.run())
        again = self.db.query("SELECT status, status_reason FROM suggestions WHERE id=?", [first["id"]])[0]
        self.assertEqual(again["status"], "descartada")

    def test_new_version_records_changes(self):
        res = import_deck(self.db, KWIA.replace("1 Horn of Greed\n", "1 Cultivate\n"))
        self.assertEqual(res["status"], "actualizado")
        rows = self.db.query("SELECT card_name, direction FROM changes ORDER BY card_name")
        self.assertEqual([(r["card_name"], r["direction"]) for r in rows], [("Cultivate", "in"), ("Horn of Greed", "out")])
        self.assertEqual(import_deck(self.db, KWIA.replace("1 Horn of Greed\n", "1 Cultivate\n"))["status"], "sin cambios")

    def test_seed_real_decks(self):
        db = fresh_db()
        out = seed(db, sorted(str(p) for p in DECKS.glob("*.txt")), ["kwia-vigorbloom"])
        self.assertEqual(len(out), len(list(DECKS.glob("*.txt"))))
        tiers = {r["slug"]: r["tier"] for r in db.query("SELECT slug, tier FROM decks")}
        self.assertEqual(tiers["kwia-vigorbloom"], "principal")
        self.assertEqual(tiers["the-scarab-god"], "secundario")


if __name__ == "__main__":
    unittest.main()


class DirectTest(unittest.TestCase):
    def test_direct_improvement_and_profile(self):
        """Mejora directa: misma función por menos maná / con algo más; el motor de maná suma ramp."""
        from mtgjob.engine import Context, Deck, Engine
        from mtgjob import profile
        def c(n, roles, cmc, text="", t="Sorcery"):
            return {"name": n, "is_land": 0, "roles": json.dumps(roles), "color_identity": "W", "legal_commander": 1,
                    "oracle_text": text, "cmc": cmc, "type_line": t}
        cards = {"Old": c("Old", ["removal"], 4, "Destroy target creature."),
                 "Cheap": c("Cheap", ["removal"], 2, "Destroy target creature.", "Instant"),
                 "Pricey": c("Pricey", ["removal"], 5, "Destroy target creature."),
                 "Kwia": c("Kwia", [], 6, "Whenever you gain life, create a Lotus artifact token (once per turn).", "Creature")}
        settings = {"weight_inclusion": .5, "weight_synergy": .5, "weight_deficit": 20, "tier_weight_principal": 3,
                    "tier_weight_secundario": 1, "min_gain": 1}
        ctx = Context(cards, {"k": {}}, {"k": {"num_decks": 100, "role_avgs": {"removal": 1}}},
                      {"Cheap": {"known": 1, "free_qty": 1}, "Pricey": {"known": 1, "free_qty": 1}}, {}, settings)
        prof = profile.read(None, [cards["Kwia"]["oracle_text"]])
        self.assertTrue(prof["mana"]["on"])
        self.assertEqual(prof["mana"]["ramp_equiv"], 4)
        deck = Deck(1, "Kwia", "principal", ["Kwia"], "W", {"Old": 1, "Plains": 98}, slug="k",
                    ranges={"removal": {"lo": 1, "hi": 1, "typ": 1}}, ramp_bonus=4)
        eng = Engine([deck], ctx)
        self.assertEqual(eng._roles_have[1]["ramp"], 4)
        got = {s["card"]: s for s in eng.suggest()}
        self.assertIn("Cheap", got)
        self.assertEqual(got["Cheap"]["kind"], "directa")
        self.assertEqual(got["Cheap"]["out"]["name"], "Old")
        self.assertNotIn("Pricey", got)   # cuesta más: no es mejora directa


class DirectCompareTest(unittest.TestCase):
    def c(self, name, cost, cmc, t, text):
        return {"name": name, "mana_cost": cost, "cmc": cmc, "type_line": t, "oracle_text": text, "is_land": 0}

    def test_bad_pairs_rejected(self):
        from mtgjob.direct import compare
        C = self.c
        deck = [C("x", "{G}", 1, "Creature — Elf", "")] * 30 + [C("y", "{W}", 1, "Enchantment", "")] * 4
        pairs = [
            (C("Unlucky Cabbage Merchant", "{1}{G}", 2, "Creature — Human Citizen", "When this creature enters, create a Food token. Whenever you sacrifice a Food, you may search your library for a basic land card, put it onto the battlefield tapped, then shuffle. If you do, put this creature on the bottom of its owner's library."),
             C("Hexhaven Invigorator", "{G}{G}{G}{G}", 4, "Creature — Chimera Horror", "Vigilance\nWhenever this creature is dealt damage, you may search your library for up to that many land cards, put them onto the battlefield tapped, then shuffle.")),
            (C("Staff of the Storyteller", "{1}{W}", 2, "Artifact", "When this artifact enters, create a 1/1 white Spirit creature token with flying.\nWhenever you create one or more creature tokens, put a story counter on this artifact.\n{W}, {T}, Remove a story counter from this artifact: Draw a card."),
             C("Elemental Bond", "{2}{G}", 3, "Enchantment", "Whenever a creature you control with power 3 or greater enters, draw a card.")),
            (C("Sythis, Harvest's Hand", "{G}{W}", 2, "Legendary Enchantment Creature — Nymph", "Whenever you cast an enchantment spell, you gain 1 life and draw a card."),
             C("Beast Whisperer", "{2}{G}{G}", 4, "Creature — Elf Druid", "Whenever you cast a creature spell, draw a card.")),
            (C("Demonic Bargain", "{2}{B}", 3, "Sorcery", "Exile the top thirteen cards of your library, then search your library for a card. Put that card into your hand, then shuffle."),
             C("Diabolic Tutor", "{2}{B}{B}", 4, "Sorcery", "Search your library for a card, put that card into your hand, then shuffle.")),
            (C("Go for the Throat", "{1}{B}", 2, "Instant", "Destroy target nonartifact creature."),
             C("Murder", "{1}{B}{B}", 3, "Instant", "Destroy target creature.")),
        ]
        for a, b in pairs:
            self.assertIsNone(compare(a, b, deck, "WUBRG"), f"{a['name']} no debería mejorar a {b['name']}")

    def test_good_pairs(self):
        from mtgjob.direct import compare
        C = self.c
        r = compare(C("Arcane Signet", "{2}", 2, "Artifact", "{T}: Add one mana of any color in your commander's color identity."),
                    C("Mind Stone", "{2}", 2, "Artifact", "{T}: Add {C}.\n{1}, {T}, Sacrifice this artifact: Draw a card."), [], "WG")
        self.assertIsNone(r)   # Mind Stone además roba: Signet no hace todo
        r = compare(C("Swords to Plowshares", "{W}", 1, "Instant", "Exile target creature. Its controller gains life equal to its power."),
                    C("Journey to Nowhere", "{1}{W}", 2, "Enchantment", "When this enchantment enters, exile target creature."), [], "W")
        self.assertIsNone(r)   # una es instantáneo y la otra encantamiento: tipos distintos
        r = compare(C("Counterspell", "{U}{U}", 2, "Instant", "Counter target spell."),
                    C("Cancel", "{1}{U}{U}", 3, "Instant", "Counter target spell."), [], "U")
        self.assertEqual(r["confidence"], "alta")
        r = compare(C("Beast Whisperer", "{2}{G}{G}", 4, "Creature — Elf Druid", "Whenever you cast a creature spell, draw a card."),
                    C("Sythis, Harvest's Hand", "{G}{W}", 2, "Legendary Enchantment Creature — Nymph", "Whenever you cast an enchantment spell, you gain 1 life and draw a card."),
                    [C("x", "{G}", 1, "Creature — Elf", "")] * 30, "WG")
        self.assertIsNone(r)   # cuesta más


class PriorityTest(unittest.TestCase):
    def test_weights_and_donors(self):
        from mtgjob.engine import Context, Deck, Engine
        settings = {"weight_inclusion": .5, "weight_synergy": .5, "weight_deficit": 20, "tier_weight_principal": 3,
                    "tier_weight_secundario": 1, "min_gain": 1}
        ctx = Context({}, {}, {}, {}, {}, settings)
        mk = lambda i, tier, p: Deck(i, f"D{i}", tier, [f"C{i}"], "G", {}, priority=p)
        main, a, b, c, free = mk(1, "principal", None), mk(2, "secundario", 1), mk(3, "secundario", 2), mk(4, "secundario", 3), mk(5, "secundario", None)
        eng = Engine([main, a, b, c, free], ctx)
        self.assertEqual(eng._weight(a), 1.5)
        self.assertEqual(eng._weight(b), 1.25)
        self.assertEqual(eng._weight(c), 1.0)
        self.assertEqual(eng._weight(free), 1.0)
        self.assertEqual(eng._weight(main), 3)
        self.assertTrue(eng._can_donate(a, b))      # decide la ganancia neta, no el tipo de mazo
        self.assertTrue(eng._can_donate(main, a))
        self.assertFalse(eng._can_donate(a, a))


class LandUpgradeTest(unittest.TestCase):
    def test_canopy_vista_for_basic(self):
        from mtgjob.engine import Context, Deck, Engine
        def land(n, prod, text, tl="Land"):
            return {"name": n, "is_land": 1, "produced_mana": prod, "oracle_text": text, "type_line": tl, "color_identity": prod, "legal_commander": 1}
        cards = {
            "Canopy Vista": land("Canopy Vista", "GW", "({T}: Add {G} or {W}.)\nThis land enters tapped unless you control two or more basic lands.", "Land — Forest Plains"),
            "Scoured Barrens": land("Scoured Barrens", "WB", "This land enters tapped.\nWhen this land enters, you gain 1 life.\n{T}: Add {W} or {B}."),
            "Tranquil Expanse": land("Tranquil Expanse", "GW", "This land enters tapped.\n{T}: Add {G} or {W}.\nCycling {2}"),
            "Plains": land("Plains", "W", "", "Basic Land — Plains"), "Forest": land("Forest", "G", "", "Basic Land — Forest"),
        }
        settings = {"weight_inclusion": .5, "weight_synergy": .5, "weight_deficit": 20, "tier_weight_principal": 3,
                    "tier_weight_secundario": 1, "min_gain": 1}
        inv = {"Canopy Vista": {"known": True, "free_qty": 1}}
        ctx = Context(cards, {}, {}, inv, {}, settings)
        kwia = Deck(1, "Kwia", "principal", ["Kwia"], "GW", {"Plains": 8, "Forest": 14, "Tranquil Expanse": 1})
        eng = Engine([kwia], ctx)
        ups = eng.land_upgrades(kwia, eng.owned_names())
        self.assertEqual([(u["card"], u["out"]["name"]) for u in ups], [("Canopy Vista", "Tranquil Expanse")])  # sale la que siempre entra girada
        self.assertEqual([a["name"] for a in ups[0]["alternatives"]], ["Forest", "Plains"])          # se puede elegir una básica
        kwia2 = Deck(2, "Kwia", "principal", ["Kwia"], "GW", {"Plains": 8, "Forest": 14})
        eng2 = Engine([kwia2], ctx)
        ups = eng2.land_upgrades(kwia2, eng2.owned_names())
        self.assertEqual([(u["card"], u["out"]["name"]) for u in ups], [("Canopy Vista", "Forest")])


class PlanTest(unittest.TestCase):
    """Plan del mazo: ejemplos reales de sugerencias malas (Ingris infectar + proliferar)."""
    PLAN = {"wins": ["veneno"], "wants": ["ataque"], "spends": ["contadores_m1"], "protects": ["criaturas"], "protected": []}

    def c(self, n, text, roles=(), type_line="Creature — Test", power=2):
        return {"name": n, "is_land": 0, "roles": json.dumps(list(roles)), "color_identity": "B", "legal_commander": 1,
                "oracle_text": text, "type_line": type_line, "power": power, "cmc": 3}

    def test_fit(self):
        from mtgjob import plan as P
        krenko = self.c("Krenko", "{T}: Create X 1/1 red Goblin creature tokens, where X is the number of Goblins you control.")
        stinger = self.c("Plague Stinger", "Flying\nInfect")
        anthem = self.c("Firebender", "Creatures you control get +1/+0. Whenever a creature you control attacks, it gains haste.")
        sac = self.c("Altar", "Sacrifice a creature: Draw a card.", type_line="Artifact")
        self.assertTrue(P.fit(krenko, self.PLAN, {"infectar"}, False, False)["off"])
        fire = self.c("Firebender Ascension", "When this enchantment enters, create a 2/2 red Soldier creature token with "
                      "firebending 1. Whenever a creature you control attacking causes a triggered ability to trigger, put a quest counter.",
                      type_line="Enchantment")
        self.assertIn("fichas sin infectar", P.fit(fire, self.PLAN, {"infectar"}, True, True)["off"])   # aunque active al comandante
        self.assertIsNone(P.fit(anthem, self.PLAN, {"infectar"}, False, True)["off"])   # potenciar sirve al veneno
        draw = self.c("Sign in Blood", "Target player draws two cards and loses 2 life.", type_line="Sorcery")
        self.assertIsNone(P.fit(draw, self.PLAN, {"infectar"}, False, False)["off"])    # función por texto
        self.assertTrue(P.fit(stinger, self.PLAN, {"infectar"}, False, False)["plan_hit"])
        self.assertLess(P.fit(sac, self.PLAN, set(), True, False)["score"], 0)     # cuida sus criaturas
        aristo = {**self.PLAN, "spends": ["criaturas"], "protects": []}
        self.assertGreater(P.fit(sac, aristo, set(), True, False)["score"], 0)     # en un mazo de sacrificio suma
        self.assertTrue(P.piece(stinger, "Plague Stinger", self.PLAN, {"infectar"}))
        self.assertIsNone(P.read(None))
        self.assertEqual(P.ignored_drawbacks({"spends": ["vida"]}), {"pierde vida", "te hace daño"})

    def test_engine_filters_and_protects(self):
        from mtgjob.engine import Context, Deck, Engine
        cards = {"Krenko": self.c("Krenko", "{T}: Create X 1/1 red Goblin creature tokens."),
                 "Stinger": self.c("Stinger", "Flying\nInfect"),
                 "Blightbelly": self.c("Blightbelly", "Infect"),
                 "Ares": self.c("Ares", "Whenever a creature you control attacks, it gets +1/+0.")}
        edh = {"i": {"Krenko": {"inclusion": 60, "synergy": 20}}}
        settings = {"weight_inclusion": .25, "weight_synergy": .5, "weight_deficit": 20, "tier_weight_principal": 3,
                    "tier_weight_secundario": 1, "min_gain": 1}
        ctx = Context(cards, edh, {"i": {"num_decks": 100, "role_avgs": {}}},
                      {"Krenko": {"known": 1, "free_qty": 1}, "Stinger": {"known": 1, "free_qty": 1}}, {}, settings)
        deck = Deck(9, "Ingris", "principal", ["Ingris"], "B", {"Blightbelly": 1, "Ares": 1, "Swamp": 97}, slug="i",
                    plan=self.PLAN, mechanics={"infectar", "proliferar"}, role="prioridad")
        eng = Engine([deck], ctx)
        got = {s["card"]: s for s in eng.suggest()}
        self.assertNotIn("Krenko", got)
        self.assertIn("Krenko", [f["card"] for f in eng.filtered[9]])
        self.assertEqual(got["Stinger"]["out"]["name"], "Ares")              # Blightbelly es pieza del plan
        self.assertIn(got["Stinger"]["conf"], {"fuerte", "buena"})


class PreconHistoryTest(unittest.TestCase):
    def test_precon_echo_and_removed(self):
        """Captain America: cartas del precon que ella sacó no vuelven; el % de EDHREC del precon no cuenta."""
        from mtgjob.engine import Context, Deck, Engine
        c = lambda n: {"name": n, "is_land": 0, "roles": "[]", "color_identity": "W", "legal_commander": 1,  # noqa: E731
                       "oracle_text": "Whenever you cast a spell, create a 1/1 token.", "type_line": "Creature", "cmc": 3}
        cards = {n: c(n) for n in ["Falcon", "Quinjet", "Mine", "Old"]}
        edh = {"cap": {"Falcon": {"inclusion": 70, "synergy": 66}, "Quinjet": {"inclusion": 60, "synergy": 56}}}
        settings = {"weight_inclusion": .25, "weight_synergy": .5, "weight_deficit": 20, "tier_weight_principal": 3,
                    "tier_weight_secundario": 1, "min_gain": 1}
        inv = {n: {"known": 1, "free_qty": 1} for n in ["Falcon", "Quinjet"]}
        ctx = Context(cards, edh, {"cap": {"num_decks": 100, "role_avgs": {}}}, inv, {}, settings)
        deck = Deck(7, "Captain", "principal", ["Cap"], "W", {"Mine": 1, "Old": 1, "Plains": 97}, slug="cap",
                    precon_echo={"Falcon", "Quinjet"}, removed={"Falcon": "2026-12-01T00:00:00Z"})
        eng = Engine([deck], ctx)
        got = {s["card"]: s for s in eng.suggest()}
        self.assertNotIn("Falcon", got)
        self.assertIn("salió de este mazo", eng.filtered[7][0]["reason"])
        t = eng.terms("Quinjet", deck)
        self.assertTrue(t["precon_echo"])
        self.assertLessEqual(t["inclusion"], 10)
        self.assertEqual(t["synergy"], 0)


class TribeTest(unittest.TestCase):
    def test_commander_tribe(self):
        """Captain America pide Heroes: una carta que crea fichas no lo activa; un Hero sí."""
        from mtgjob.engine import Context, Deck, Engine
        mk = lambda n, tl, tx: {"name": n, "is_land": 0, "roles": "[]", "color_identity": "W", "legal_commander": 1,  # noqa: E731
                                "oracle_text": tx, "type_line": tl, "cmc": 3}
        cards = {"Tataru": mk("Tataru", "Legendary Creature — Dwarf Advisor", "create a tapped Treasure token."),
                 "Fury": mk("Fury", "Legendary Creature — Human Hero", "Hero spells you cast cost {1} less.")}
        settings = {"weight_inclusion": .25, "weight_synergy": .5, "weight_deficit": 20, "tier_weight_principal": 3,
                    "tier_weight_secundario": 1, "min_gain": 1}
        ctx = Context(cards, {"cap": {}}, {"cap": {"num_decks": 100, "role_avgs": {}}}, {}, {}, settings)
        deck = Deck(7, "Captain", "principal", ["Cap"], "W", {"Fury": 1}, slug="cap", commander_tags={"tokens", "counters"},
                    tribe={"Hero"})
        eng = Engine([deck], ctx)
        self.assertEqual(eng.terms("Tataru", deck)["commander_tags"], [])
        self.assertEqual(eng.terms("Fury", deck)["commander_tags"][0]["label"], "es Hero")


class SinkTest(unittest.TestCase):
    def test_x_spells_with_mana_engine(self):
        """Kwia (motor de maná): las hidras con X valen; Lifeblood Hydra gana vida."""
        from mtgjob.engine import Context, Deck, Engine
        from mtgjob.tags import card_tags
        hydra = {"name": "Lifeblood Hydra", "is_land": 0, "roles": "[]", "color_identity": "G", "legal_commander": 1,
                 "mana_cost": "{X}{G}{G}", "type_line": "Creature — Hydra", "cmc": 2,
                 "oracle_text": "Trample\nThis creature enters with X +1/+1 counters on it.\nWhen this creature dies, you gain life and draw cards equal to its power."}
        self.assertIn("lifegain", card_tags(hydra))
        self.assertNotIn("lifegain", card_tags({"oracle_text": "Whenever you gain life, draw a card."}))
        settings = {"weight_inclusion": .25, "weight_synergy": .5, "weight_deficit": 20, "tier_weight_principal": 3,
                    "tier_weight_secundario": 1, "min_gain": 1}
        ctx = Context({"Lifeblood Hydra": hydra}, {"k": {}}, {"k": {"num_decks": 100, "role_avgs": {}}}, {}, {}, settings)
        with_engine = Deck(1, "Kwia", "principal", ["Kwia"], "G", {}, slug="k", ramp_bonus=4)
        without = Deck(2, "Otro", "principal", ["Kwia"], "G", {}, slug="k")
        eng = Engine([with_engine, without], ctx)
        self.assertEqual(eng.terms("Lifeblood Hydra", with_engine)["sink"], 25.0)
        self.assertEqual(eng.terms("Lifeblood Hydra", without)["sink"], 0.0)


class PlanCombatTest(unittest.TestCase):
    def test_kwia_combat_plan_keeps_creatures(self):
        """Kwia con plan combate: criaturas que pegan, fichas y cartas con vida no quedan filtradas."""
        from mtgjob import plan as P
        plan = {"wins": ["combate"], "wants": ["vida", "ataque"], "spends": [], "protects": ["mano", "criaturas"], "protected": []}
        crusader = {"oracle_text": "Crusader of Odric's power and toughness are each equal to the number of creatures you control.",
                    "type_line": "Creature — Human Soldier", "power": "*"}
        secure = {"oracle_text": "Create X 1/1 white Warrior creature tokens.", "type_line": "Instant"}
        twilight = {"oracle_text": "You gain X life. Create X 1/1 colorless Phyrexian Mite artifact creature tokens with toxic 1.",
                    "type_line": "Sorcery"}
        hydra = {"oracle_text": "This creature enters with X +1/+1 counters on it.", "type_line": "Creature — Hydra",
                 "power": "0", "mana_cost": "{X}{G}"}
        for c in (crusader, secure, hydra):
            self.assertIsNone(P.fit(c, plan, set(), False, False)["off"], c["oracle_text"])
        self.assertIsNone(P.fit(twilight, plan, set(), True, True)["off"])
        self.assertIsNone(P.fit({"oracle_text": "Draw a card.", "type_line": "Sorcery"}, plan, set(), False, False, True)["off"])


class NameLandsTest(unittest.TestCase):
    def test_spock_new_names_and_fetch(self):
        """Spock (tierras con nombre distinto, landfall): sale un Forest repetido, entran nombre nuevo y fetch."""
        from mtgjob.engine import Context, Deck, Engine
        land = lambda n, text, prod: {"name": n, "is_land": 1, "roles": "[]", "color_identity": "", "legal_commander": 1,  # noqa: E731
                                      "oracle_text": text, "type_line": "Land", "produced_mana": prod, "cmc": 0}
        cards = {"Temple Garden": land("Temple Garden", "({T}: Add {G} or {W}.) As this land enters, you may pay 2 life. If you don't, it enters tapped.", "GW"),
                 "Riveteers Overlook": land("Riveteers Overlook", "{T}, Sacrifice this land: Search your library for a basic Swamp, Mountain, or Forest card, put it onto the battlefield tapped, then shuffle.", ""),
                 "Forest": land("Forest", "", "G"), "Plains": land("Plains", "", "W"), "Island": land("Island", "", "U")}
        settings = {"weight_inclusion": .25, "weight_synergy": .5, "weight_deficit": 20, "tier_weight_principal": 3,
                    "tier_weight_secundario": 1, "min_gain": 1}
        inv = {"Temple Garden": {"known": 1, "free_qty": 1}, "Riveteers Overlook": {"known": 1, "free_qty": 1}}
        ctx = Context(cards, {"s": {}}, {"s": {"num_decks": 100, "role_avgs": {}}}, inv, {}, settings)
        deck = Deck(10, "Spock", "secundario", ["Spock"], "GWU", {"Forest": 6, "Plains": 2, "Island": 2}, slug="s",
                    name_lands=True, landfall=True)
        eng = Engine([deck], ctx)
        got = {d["card"]: d for d in eng.land_upgrades(deck, eng.owned_names())}
        self.assertEqual(got["Riveteers Overlook"]["out"]["name"], "Forest")
        self.assertIn("Temple Garden", got)
        self.assertGreater(got["Riveteers Overlook"]["gain"], 0)


class Fixes13Test(unittest.TestCase):
    """13-12-2026: combate no regala puntos, Zuko fuera en Ingris, −1/−1 propios, Food = vida, tipo en plural."""
    INGRIS = {"wins": ["veneno"], "wants": ["ataque"], "spends": ["contadores_m1"], "protects": ["criaturas"], "protected": []}
    COMBAT = {"wins": ["combate"], "wants": [], "spends": [], "protects": [], "protected": []}

    def test_plan_rules(self):
        from mtgjob import plan as P
        from mtgjob.tags import card_tags
        zuko = {"oracle_text": "Whenever this creature attacks, it deals 1 damage to each opponent.", "type_line": "Creature — Human", "power": "3"}
        self.assertIn("criatura sin infectar", P.fit(zuko, self.INGRIS, {"infectar"}, False, True)["off"])
        bsz = {"oracle_text": "Put X -1/-1 counters on each creature. Shuffle Black Sun's Zenith into its owner's library.", "type_line": "Sorcery"}
        self.assertEqual(P.resources_of(bsz), {"criaturas"})
        self.assertLess(P.fit(bsz, self.INGRIS, set(), True, False)["score"], 0)
        bear = {"oracle_text": "", "type_line": "Creature — Bear", "power": "4"}
        f = P.fit(bear, self.COMBAT, set(), False, False)
        self.assertIsNone(f["off"])
        self.assertEqual(f["score"], 0)                       # una criatura cualquiera no suma +25
        anthem = {"oracle_text": "Creatures you control get +1/+1.", "type_line": "Enchantment"}
        self.assertGreater(P.fit(anthem, self.COMBAT, set(), False, False)["score"], 0)
        self.assertIn("lifegain", card_tags({"oracle_text": "When this creature enters, create a Food token."}))
