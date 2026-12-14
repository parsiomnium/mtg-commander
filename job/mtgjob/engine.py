"""Motor de sugerencias: qué carta conviene agregar a cada mazo, cuál sale y de dónde sacarla.

Valor de una carta en un mazo (núcleo):
    a·inclusión + b·sinergia + s·estrategia + k·comandante
    - inclusión/sinergia: EDHREC del comandante. Sin dato → inclusión neutra (no 0: «sin dato» no es «mala»).
    - estrategia: uso en las estrategias elegidas (EDHREC) o, si no hay dato, si su texto sirve a la estrategia.
    - comandante: si su texto activa o aprovecha al comandante.

Balance de funciones (rangos min–máx de los mazos promedio de EDHREC):
    P = Σ funciones [ cartas fuera del rango + 0,25·|cartas − típico| ]
    Un intercambio vale  w_B · (núcleo(entra) − núcleo(sale) + c·(P_antes − P_después))
    Se descarta si deja alguna función más fuera de rango que antes. Lo mismo se revisa en el mazo que entrega.
"""
from __future__ import annotations

import hashlib
import json
import re

from dataclasses import dataclass, field

from . import direct as direct_mod
from . import lands as lands_mod
from . import plan as plan_mod
from .analysis import card_roles, role_counts
from .config import ROLE_LABELS, ROLE_TAGS, SMALL_SAMPLE
from .decklist import BASIC_LANDS
from .tags import LABELS as TAG_LABELS, card_tags, commander_match


@dataclass
class Deck:
    id: int
    name: str
    tier: str
    commanders: list[str]
    identity: str
    cards: dict[str, int]                 # sin comandantes
    slug: str | None = None               # slug EDHREC del comandante
    bracket: int = 2
    combos_almost: list[dict] = field(default_factory=list)
    themes: list[dict] = field(default_factory=list)   # estrategias elegidas: {theme, name, cards: nombre -> stats}
    ranges: dict[str, dict] = field(default_factory=dict)  # función -> {lo, hi, typ}
    strategy_tags: set[str] = field(default_factory=set)   # etiquetas que sirven a la estrategia (elegida o escrita)
    commander_tags: set[str] = field(default_factory=set)
    kept: set[str] = field(default_factory=set)            # «la elegí a propósito»: nunca se propone sacarla
    ramp_bonus: int = 0                                    # perfil: el motor de maná cuenta como N cartas de ramp
    priority: int | None = None                            # orden entre secundarios (1 = más prioridad)
    role: str = "donante"                                  # prioridad | proyecto | donante | intocable
    max_usd: float | None = None                           # tope de precio por carta (US$ CK), p. ej. Captain = 10
    plan: dict | None = None                               # plan del mazo (ver plan.py); None = sin plan guardado
    mechanics: set[str] = field(default_factory=set)       # mecánicas clave (deck_mechanics)
    precon_echo: set[str] = field(default_factory=set)     # cartas del precon de este comandante (EDHREC las infla)
    removed: dict[str, str] = field(default_factory=dict)  # cartas que salieron de este mazo -> fecha (no vuelven solas)
    tribe: set[str] = field(default_factory=set)           # tipo que pide el comandante («another Hero you control»)
    name_lands: bool = False                               # el comandante cuenta tierras con nombre distinto (Spock)
    landfall: bool = False                                 # mazo de landfall: las fetch disparan dos veces

    @property
    def total(self) -> int:
        return sum(self.cards.values()) + len(self.commanders)

    @property
    def building(self) -> bool:
        return self.total < 100


@dataclass
class Context:
    cards: dict[str, dict]                         # nombre -> fila de `cards`
    edhrec: dict[str, dict[str, dict]]             # slug -> nombre -> {inclusion, synergy}
    edhrec_meta: dict[str, dict]                   # slug -> {num_decks, role_avgs}
    inventory: dict[str, dict]                     # nombre -> {known, free_qty}
    prices: dict[str, dict]                        # nombre -> {usd, source}
    settings: dict[str, float]
    disliked: set[str] = field(default_factory=set)   # cartas que no le gustan: nunca se sugieren
    direct_rejects: set[tuple[str, str]] = field(default_factory=set)   # pares (entra, sale) marcados «no es mejora»
    reject_cats: dict[str, int] = field(default_factory=dict)           # cuántos rechazos por tipo de carta


def _legal(card: dict | None, deck: Deck) -> bool:
    if not card or not card.get("legal_commander", 1):
        return False
    return set(card.get("color_identity", "")) <= set(deck.identity)


def penalty(counts: dict[str, int], ranges: dict[str, dict]) -> float:
    p = 0.0
    for r, rg in ranges.items():
        n = counts.get(r, 0)
        p += max(0, rg["lo"] - n) + max(0, n - rg["hi"]) + 0.25 * abs(n - rg["typ"])
    return p


def outside(counts: dict[str, int], ranges: dict[str, dict]) -> dict[str, int]:
    return {r: max(0, rg["lo"] - counts.get(r, 0)) + max(0, counts.get(r, 0) - rg["hi"]) for r, rg in ranges.items()}


class Engine:
    def __init__(self, decks: list[Deck], ctx: Context):
        self.decks = decks
        self.ctx = ctx
        s = ctx.settings
        self.a, self.b, self.g = s["weight_inclusion"], s["weight_synergy"], s["weight_deficit"]
        self.s_w = s.get("weight_strategy", 0.3)
        self.k_w = s.get("weight_commander", 10.0)
        self.c_w = s.get("weight_balance", 10.0)
        self.neutral = s.get("neutral_inclusion", 10.0)
        self.r_w = s.get("weight_role", 8.0)
        self.tier_w = {"principal": s["tier_weight_principal"], "secundario": s["tier_weight_secundario"]}
        self.min_gain = s["min_gain"]
        self._roles_have: dict[int, dict[str, int]] = {}
        self._terms: dict[tuple[str, int], dict] = {}
        self._tags: dict[str, set[str]] = {}
        self._roles_cache: dict[str, list[str]] = {}
        for d in decks:
            rows = [(n, q, ctx.cards.get(n)) for n, q in d.cards.items()]
            self._roles_have[d.id] = role_counts(rows)
            if d.ramp_bonus:
                self._roles_have[d.id]["ramp"] = self._roles_have[d.id].get("ramp", 0) + d.ramp_bonus
            if not d.ranges:  # sin estrategias con datos: el rango es el promedio general
                avgs = ctx.edhrec_meta.get(d.slug or "", {}).get("role_avgs", {})
                d.ranges = {r: {"lo": v, "hi": v, "typ": v} for r, v in avgs.items() if r in ROLE_TAGS}

    # --- piezas del puntaje -------------------------------------------------
    def roles(self, name: str) -> list[str]:
        if name not in self._roles_cache:
            self._roles_cache[name] = card_roles(self.ctx.cards.get(name))
        return self._roles_cache[name]

    def terms(self, name: str, deck: Deck) -> dict:
        key = (name, deck.id)
        if key not in self._terms:
            self._terms[key] = self._compute_terms(name, deck)
        return self._terms[key]

    def _compute_terms(self, name: str, deck: Deck) -> dict:
        card = self.ctx.cards.get(name)
        stats = self.ctx.edhrec.get(deck.slug or "", {}).get(name)
        inclusion = stats["inclusion"] if stats else 0.0
        synergy = stats["synergy"] if stats else 0.0
        echo = bool(stats) and name in deck.precon_echo and name not in deck.cards   # solo las que entrarían
        if echo:   # viene en el precon: los mazos de EDHREC son casi todos el precon, su % no dice que sea buena
            inclusion, synergy = min(inclusion, self.neutral), 0.0
        inc_eff = max(inclusion, self.neutral)            # poco jugada no es mala: piso igual que sin dato
        # Estrategia: uso en las estrategias elegidas; si no hay dato, el texto de la carta
        theme_hits = []
        for t in deck.themes:
            st = t["cards"].get(name)
            if st:
                theme_hits.append({"name": t["name"], "inclusion": st["inclusion"]})
        if name not in self._tags:
            self._tags[name] = card_tags(card)
        tags = self._tags[name]
        strat_tags = sorted(tags & deck.strategy_tags)
        theme_best = max((h["inclusion"] for h in theme_hits), default=0.0)
        strategy = max(theme_best, 50.0 if strat_tags else 0.0)
        if deck.tribe and name not in deck.commanders:
            # Comandante de tipo: solo lo activa una carta de ese tipo (una ficha cualquiera no es un Hero)
            tl = (card or {}).get("type_line") or ""
            is_t = any(t in tl for t in deck.tribe) or "changeling" in ((card or {}).get("oracle_text") or "").lower()
            cmd_tags = ["tribe"] if is_t else []
        elif deck.plan and deck.plan["wants"]:      # con plan: lo que pide el comandante, exacto (fichas ≠ atacar)
            cmd_tags = sorted(tags & plan_mod.want_tags(deck.plan)) if name not in deck.commanders else []
        else:
            cmd_tags = sorted(commander_match(tags, deck.commander_tags)) if name not in deck.commanders else []
        roles = card_roles(card)
        sink = self._sink(card) if deck.ramp_bonus else 0.0
        pf = plan_mod.fit(card, deck.plan, deck.mechanics, set(roles), bool(cmd_tags), bool(sink), deck.tribe) if deck.plan else None
        core = (self.a * inc_eff + self.b * synergy + self.s_w * strategy + (self.k_w if cmd_tags else 0.0)
                + (self.r_w if roles else 0.0) + (pf["score"] if pf else 0.0) - (10.0 if pf and pf["off"] else 0.0) + sink)
        # Déficit (solo para mostrar y para mazos en construcción): la función más necesitada que cubre
        have = self._roles_have.get(deck.id, {})
        best = {"role": None, "have": None, "avg": None, "value": 0.0}
        for r in roles:
            rg = deck.ranges.get(r)
            if not rg or not rg["typ"]:
                continue
            value = max(0.0, min(1.0, (rg["typ"] - have.get(r, 0)) / rg["typ"]))
            if value > best["value"] or best["role"] is None:
                best = {"role": r, "have": have.get(r, 0), "avg": rg["typ"], "value": round(value, 3)}
        return {"inclusion": inclusion, "synergy": synergy, "edhrec": bool(stats) and not echo, "neutral": not stats or echo,
                "precon_echo": echo,
                "strategy": round(strategy, 1), "themes": theme_hits,
                "strategy_tags": [{"tag": t, "label": TAG_LABELS[t]} for t in strat_tags],
                "commander_tags": [{"tag": t, "label": ("es " + "/".join(sorted(deck.tribe))) if t == "tribe" else TAG_LABELS[t]}
                                   for t in cmd_tags],
                "plan": {"score": pf["score"], "why": [{"text": t, "ok": ok} for t, ok in pf["why"]], "off": pf["off"],
                         "hit": pf["plan_hit"]} if pf else None,
                "sink": sink, "deficit": best, "core": round(core, 2), "fit": round(core + self.g * best["value"], 2)}

    # Sumidero de maná: con motor de maná (Kwia: Lotus), las cartas con X aprovechan el maná que sobra
    SINK_W, SINK_SCALE_W = 15.0, 10.0
    _X_COST = re.compile(r"\{X\}")
    _X_SCALES = re.compile(r"\+1/\+1 counters?|draws? (?:x|cards equal|that many)|create (?:x|a number|that many)|"
                           r"deals? x damage|gain x life|gain life and draw|equal to its power", re.I)

    def _sink(self, card: dict | None) -> float:
        if not card or card.get("is_land"):
            return 0.0
        text = re.sub(r"\([^)]*\)", "", card.get("oracle_text") or "")
        if not (self._X_COST.search(card.get("mana_cost") or "") or self._X_COST.search(text)):
            return 0.0
        return self.SINK_W + (self.SINK_SCALE_W if self._X_SCALES.search(text) else 0.0)

    ROLE_W = {"prioridad": None, "proyecto": 2.0, "intocable": 1.0}

    def _weight(self, deck: Deck) -> float:
        """Peso de un mazo: prioridad = peso de Principal (3), proyecto = 2, donante = Secundario con su orden."""
        w = self.ROLE_W.get(deck.role)
        if deck.role == "prioridad" or w is None:
            return round(self.tier_w.get(deck.tier, 1.0) * self._prio_factor(deck), 3)
        return w

    def _loss_factor(self, donor: Deck) -> float:
        """Cuánto cuenta lo que pierde el mazo que cede: un donante casi no se defiende."""
        return 0.25 if donor.role == "donante" else 1.0

    def _over_budget(self, name: str, deck: Deck) -> bool:
        if not deck.max_usd:
            return False
        p = (self.ctx.prices.get(name) or {}).get("usd")
        return p is not None and p > deck.max_usd

    def _prio_factor(self, deck: Deck) -> float:
        """Secundarios ordenados: el primero pesa ×1,5 y el último ×1; los sin orden, ×1."""
        if deck.tier == "principal" or deck.priority is None:
            return 1.0
        ranked = sorted(d.priority for d in self.decks if d.tier != "principal" and d.priority is not None)
        k = len(ranked)
        pos = ranked.index(deck.priority)
        return 1.5 if k == 1 else 1 + 0.5 * (k - 1 - pos) / (k - 1)

    def _can_donate(self, donor: Deck, target: Deck) -> bool:
        """Cualquier mazo puede ceder a cualquier otro (menos un intocable): decide la ganancia neta. Los pesos dan
        la prioridad (un mazo prioridad pesa ×3, así que solo cede si la carta rinde bastante más en el otro)."""
        return donor.id != target.id and donor.role != "intocable"

    def _gc_fits(self, name: str, deck: Deck) -> bool:
        """Reglas del 14-12-2026: Clash hasta 3 Game Changers sin maná rápido; High-Power hasta 6, 3 de maná rápido."""
        from .gamechangers import FAST_MANA, allows_gc
        fast = sum(1 for n in deck.cards if n in FAST_MANA and (self.ctx.cards.get(n) or {}).get("game_changer"))
        return allows_gc(deck.bracket, self._gc_count(deck), fast, name)

    def _completes_two_card_combo(self, name: str, deck: Deck) -> bool:
        return any(c["missing"] == [name] and len(c["cards"]) == 2 for c in deck.combos_almost)

    def _gc_count(self, deck: Deck) -> int:
        return sum(1 for n in deck.cards if (self.ctx.cards.get(n) or {}).get("game_changer"))

    # --- balance --------------------------------------------------------------
    def _after(self, deck: Deck, add: str | None, remove: str | None) -> dict[str, int]:
        counts = dict(self._roles_have.get(deck.id, {}))
        for r in self.roles(add) if add else []:
            counts[r] = counts.get(r, 0) + 1
        for r in self.roles(remove) if remove else []:
            counts[r] = counts.get(r, 0) - 1
        return counts

    def balance(self, deck: Deck, add: str | None, remove: str | None) -> dict:
        before = self._roles_have.get(deck.id, {})
        after = self._after(deck, add, remove)
        ob, oa = outside(before, deck.ranges), outside(after, deck.ranges)
        worse = [r for r in deck.ranges if oa[r] > ob[r]]
        changes = []
        for r in sorted(set(self.roles(add) if add else []) ^ set(self.roles(remove) if remove else [])):
            rg = deck.ranges.get(r)
            if rg is None:
                continue
            changes.append({"role": r, "label": ROLE_LABELS.get(r, r), "before": before.get(r, 0), "after": after.get(r, 0),
                            "lo": rg["lo"], "hi": rg["hi"], "typ": rg["typ"]})
        delta = penalty(before, deck.ranges) - penalty(after, deck.ranges)
        return {"value": round(self.c_w * delta, 2), "worse": worse, "changes": changes}

    def keep_value(self, name: str, deck: Deck) -> float:
        """Cuánto pierde el mazo si sale esta carta (núcleo + daño al balance)."""
        return self.terms(name, deck)["core"] - self.balance(deck, None, name)["value"]

    # --- sugerencias -----------------------------------------------------------
    def owned_names(self) -> set[str]:
        commanders = {c for d in self.decks for c in d.commanders}
        owned = {n for d in self.decks for n in d.cards}
        owned |= {n for n, inv in self.ctx.inventory.items() if inv.get("known") and inv.get("free_qty", 0) > 0}
        return owned - commanders - BASIC_LANDS

    def _out_pool(self, deck: Deck) -> list[str]:
        pool = []
        for x in deck.cards:
            cx = self.ctx.cards.get(x)
            if x in BASIC_LANDS or not cx or cx.get("is_land") or x in deck.kept:
                continue
            if plan_mod.piece(cx, x, deck.plan, deck.mechanics):
                continue                    # pieza del plan (reloj, mecánica clave o protegida): no sale
            st = self.ctx.edhrec.get(deck.slug, {}).get(x) if deck.slug else None
            if st and st.get("inclusion", 0) >= self.STAPLE_INCL:
                continue                    # la juega la mayoría con este comandante (Sol Ring, Arcane Signet…): no sale
            if self._activates(cx, x, deck):
                continue                    # activa al comandante (gana vida en Kwia/Oloro, es Hero, es Elfo): no sale
            pool.append(x)
        return pool

    def _swap(self, name: str, deck: Deck, x: str | None, t_in: dict) -> dict | None:
        bal = self.balance(deck, name, x)
        if bal["worse"]:
            return None  # deja una función más fuera de rango: no es una mejora clara
        t_out = self.terms(x, deck) if x else None
        gain = round(self._weight(deck) * (t_in["core"] - (t_out["core"] if t_out else 0.0) + bal["value"]), 2)
        return {"x": x, "t_out": t_out, "bal": bal, "gain": gain}

    SURE_PER_DECK = 3
    OUT_OPTIONS = 5          # cuántas cartas se ofrecen para salir (la mejor + 4 alternativas)

    def redistribution(self, limit: int = 300) -> list[dict]:
        """Mejor destino de cada carta disponible (copia libre o en un mazo que puede cederla) entre los mazos
        prioridad y proyecto, con lo que gana el que recibe menos lo que pierde el que cede. Usa todas las
        candidatas que calculó suggest() (mismas reglas de bracket, presupuesto y funciones)."""
        by_id = {d.id: d for d in self.decks}
        best: dict[str, dict] = {}
        for d in getattr(self, "pool_all", []):
            target = by_id.get(d["deck_id"])
            if not target or target.role not in ("prioridad", "proyecto"):
                continue
            opts = []
            if d["source"]["status"] == "copia_libre":
                opts.append((d["gain"], None, None))
            for don in d["donors"]:
                if don["allowed"]:
                    opts.append((don["net"], don["deck_id"], don["deck"]))
            if not opts:
                continue
            net, from_id, from_name = max(opts, key=lambda o: (o[0], o[1] is None))
            outs = [{"name": (d.get("out") or {}).get("name"), "gain": d["gain"]}] + \
                   [{"name": a["name"], "gain": a["gain"]} for a in d.get("alternatives", [])]
            outs = [o for o in outs if o["name"]]
            row = {"card": d["card"], "to_id": target.id, "to": target.name, "to_role": target.role,
                   "out": outs[0]["name"] if outs else None, "from_id": from_id, "from": from_name,
                   "gain": d["gain"], "net": round(net, 2), "base_net": round(net, 2), "kind": d["kind_label"], "roles": d["roles_in"],
                   "why": (d["explain"]["in"] or [])[:2], "why_out": (d["explain"]["out"] or [])[:1],
                   "outs": [{"name": o["name"], "net": round(net - (d["gain"] - o["gain"]), 2)} for o in outs]}
            prev = best.get(d["card"])
            if not prev or row["net"] > prev["net"]:
                best[d["card"]] = row
        # Reparto: cada carta que sale se usa una sola vez por mazo (si no, todas proponen sacar la misma).
        used: dict[int, set[str]] = {}
        for r in sorted(best.values(), key=lambda r: -r["base_net"]):
            taken = used.setdefault(r["to_id"], set())
            pick = next((o for o in r["outs"] if o["name"] not in taken and o["net"] >= self.min_gain), None)
            if pick:
                r["out"], r["net"] = pick["name"], pick["net"]
                taken.add(pick["name"])
            r["repeat"] = bool(r["outs"]) and pick is None    # sin opciones = el mazo tiene espacio
        return sorted(best.values(), key=lambda r: -r["net"])[:limit]

    FILTERED_PER_DECK = 30
    STAPLE_INCL = 60.0
    _TRIBAL_SUPPORT = re.compile(r"choose a creature type|of the chosen type|creature type of your choice", re.I)
    _STRONG_WANTS = {"vida", "fichas", "contadores", "sacrificio", "entra"}   # «ataque» es muy amplio para proteger

    def _activates(self, card: dict, name: str, deck: Deck) -> bool:
        """Carta del mazo que el comandante necesita: no se propone para salir."""
        if deck.tribe:
            tl = card.get("type_line") or ""
            text = card.get("oracle_text") or ""
            if any(t in tl for t in deck.tribe) or "changeling" in text.lower() or bool(self._TRIBAL_SUPPORT.search(text)):
                return True
        if deck.plan and set(deck.plan["wants"]) & self._STRONG_WANTS:
            want = plan_mod.want_tags({**deck.plan, "wants": [w for w in deck.plan["wants"] if w in self._STRONG_WANTS]})
            return bool(card_tags(card) & want)
        return False

    @staticmethod
    def _doubtful(t: dict) -> bool:
        pf = t.get("plan")
        if pf:
            return not pf["hit"] and t["neutral"]
        return t["neutral"] and not t["strategy_tags"] and not t["commander_tags"]

    def suggest(self, per_deck: int = 20, total: int = 150) -> list[dict]:
        self.pool_all: list[dict] = []
        self.filtered: dict[int, list[dict]] = {}
        out: list[dict] = []
        directs: list[dict] = []
        owned = self.owned_names()
        for target in self.decks:
            if not target.slug or target.slug not in self.ctx.edhrec:
                continue
            pool = self._out_pool(target)
            found = []
            fronts = {n.split(" // ")[0] for n in target.cards}
            seen: set[str] = set()
            for name in sorted(owned, key=lambda n: -len(n)):   # «A // B» antes que «A»: una sola vez por carta
                card = self.ctx.cards.get(name)
                front = name.split(" // ")[0]
                if front in seen or front in fronts:
                    continue
                seen.add(front)
                if name in self.ctx.disliked:
                    continue
                if name in target.cards or name in target.commanders or not _legal(card, target):
                    continue
                if card.get("is_land") or self._over_budget(name, target):
                    continue
                # Respeta el bracket en que se juega el mazo y no completa combos (no es su estilo).
                if card.get("game_changer") and not self._gc_fits(name, target):
                    continue
                if target.bracket <= 3 and self._completes_two_card_combo(name, target):
                    continue
                if name in target.removed:   # salió de este mazo: fue a propósito, no vuelve solo
                    self.filtered.setdefault(target.id, []).append(
                        {"card": name, "reason": f"salió de este mazo el {target.removed[name][:10]}", "core": 1000.0,
                         "inclusion": 0.0, "edhrec": False})
                    continue
                t_in = self.terms(name, target)
                if t_in["plan"] and t_in["plan"]["off"]:
                    self.filtered.setdefault(target.id, []).append(
                        {"card": name, "reason": t_in["plan"]["off"], "core": t_in["core"] + 10.0,
                         "inclusion": t_in["inclusion"], "edhrec": t_in["edhrec"]})
                    continue
                # Cartas propias que nadie juega también cuentan si hacen algo para el mazo
                if not t_in["edhrec"] and not t_in["themes"] and not t_in["strategy_tags"] and not t_in["commander_tags"] \
                        and not card_roles(card) and not (t_in["plan"] and t_in["plan"]["hit"]) and not t_in["sink"]:
                    continue
                if target.building:
                    swaps = [s for s in [self._swap(name, target, None, t_in)] if s]
                else:
                    swaps = [s for s in (self._swap(name, target, x, t_in) for x in pool) if s]
                if not swaps:
                    continue
                swaps.sort(key=lambda s: (-s["gain"], s["x"] or ""))
                if swaps[0]["gain"] < self.min_gain:
                    continue
                found.append((name, t_in, swaps))
            fl = self.filtered.get(target.id, [])
            fl.sort(key=lambda f: -f["core"])
            del fl[self.FILTERED_PER_DECK:]
            # Orden por ganancia real. Cada carta que sale se usa una sola vez (si no, todas sacan la misma).
            # Las dudosas (sin dato ni encaje) eligen salida al final: no le quitan la salida a una carta con motivos
            found.sort(key=lambda f: (self._doubtful(f[1]), -f[2][0]["gain"]))
            taken: set[str] = set()
            details = []
            for name, t_in, swaps in found:
                ok = [s for s in swaps if s["gain"] >= self.min_gain]
                pick = next((s for s in ok if s["x"] is None or s["x"] not in taken), None)
                if pick is None:
                    self.skipped = getattr(self, "skipped", []) + [(target.id, name, [(s["x"], s["gain"]) for s in swaps[:4]])]
                    continue    # sus salidas ya las usa un cambio mejor: sería el mismo cambio repetido
                if pick["x"]:
                    taken.add(pick["x"])
                alts = [s for s in swaps if s is not pick][:self.OUT_OPTIONS - 1]
                details.append(self._detail(name, target, t_in, pick, alts))
            found = details
            self.pool_all.extend(found)              # todas (sin cortar), para la vista de redistribución
            found.sort(key=lambda s: -s["gain"])
            picked = found[:per_deck]
            # Mejoras directas (carta por carta): aparecen aunque las funciones estén en rango
            have_names = {s["card"] for s in picked}
            direct = [d for d in self.direct(target, owned, pool) if d["card"] not in have_names]
            out.extend(picked)
            directs.extend(direct[:self.DIRECT_PER_DECK])
            have_names |= {d["card"] for d in direct}
            directs.extend([d for d in self.land_upgrades(target, owned) if d["card"] not in have_names][:self.LANDS_PER_DECK + (2 if target.name_lands or target.landfall else 0)])
        out.sort(key=lambda s: -s["gain"])
        # Cada mazo tiene asegurado su top 3 (si no, lo que falta en otros mazos tapa las mejoras de los que están bien)
        keep, seen = [], {}
        for s in out:
            if seen.get(s["deck_id"], 0) < self.SURE_PER_DECK:
                keep.append(s)
                seen[s["deck_id"]] = seen.get(s["deck_id"], 0) + 1
        rest = [s for s in out if s not in keep][:max(0, total - len(keep))]
        out = sorted(keep + rest, key=lambda s: -s["gain"])
        # Las mejoras directas no compiten por el tope general (si no, lo que falta en otros mazos las tapa)
        return out + sorted(directs, key=lambda s: -s["gain"])

    # --- mejora directa -------------------------------------------------------------
    DIRECT_PER_DECK = 4
    _SPEED = ("Instant",)

    def _fast(self, card: dict) -> bool:
        return any(t in (card.get("type_line") or "") for t in self._SPEED) or "flash" in (card.get("oracle_text") or "").lower()

    def _tags_of(self, name: str) -> set[str]:
        if name not in self._tags:
            self._tags[name] = card_tags(self.ctx.cards.get(name))
        return self._tags[name]

    @staticmethod
    def _family(card: dict) -> str:
        t = card.get("type_line") or ""
        if "Creature" in t:
            return "creature"
        if "Planeswalker" in t:
            return "planeswalker"
        if "Instant" in t or "Sorcery" in t:
            return "spell"
        return "permanent"

    _COST_TRICK = re.compile(r"less to cast|costs? \{?\d*\}? ?less|\{X\}|\bsuspend\b|\bevoke\b|\baffinity\b|\bconvoke\b|"
                             r"\bimprovise\b|\bdelve\b|\bemerge\b|\bprototype\b|without paying", re.I)

    def _odd_cost(self, card: dict) -> bool:
        """El coste impreso no refleja lo que se paga (reducciones, X, suspender…): no se compara por coste."""
        return bool(self._COST_TRICK.search(f"{card.get('mana_cost') or ''} {card.get('oracle_text') or ''}")) \
            or ((card.get("cmc") or 0) == 0 and not card.get("is_land"))

    # Efectos concretos (del texto, sin recordatorios entre paréntesis): «hace lo mismo» = la nueva tiene todos los de la que sale
    _ATOMS = {
        "destruye criatura": r"destroy (?:target|up to one target|each|all) [^.]*creature",
        "exilia criatura": r"exile (?:target|up to one target) [^.]*creature",
        "saca permanente": r"(?:destroy|exile) (?:target|up to one target) (?:nonland )?permanent",
        "saca artefacto o encantamiento": r"(?:destroy|exile) (?:target|up to one target|all|each) [^.]*(?:artifact|enchantment)",
        "limpia la mesa": r"(?:destroy|exile) (?:all|each) |all creatures get -|each creature gets -",
        "roba": r"\bdraws? (?:a|an|one|two|three|four|x|that many) cards?",
        "busca tierras": r"search your library for [^.]*land",
        "busca una carta": r"search your library for a card",
        "da maná": r"\badd (?:\{|one mana|two mana|three mana|x mana|an amount)",
        "contrarresta": r"counter target",
        "devuelve a la mano": r"return [^.]*target [^.]* to (?:its|their) owner's hand",
        "crea fichas": r"\bcreate[^.]*token",
        "gana vida": r"\bgain \d+ life|\blifelink\b|gains? that much life",
        "recupera del cementerio": r"return [^.]*from your graveyard",
        "hace daño": r"deals? (?:\d+|x) damage",
        "potencia": r"gets? \+\d|\+1/\+1 counter",
    }
    _ATOM_RX = {k: re.compile(v, re.I) for k, v in _ATOMS.items()}

    def _atoms(self, card: dict) -> set[str]:
        text = re.sub(r"\([^)]*\)", "", card.get("oracle_text") or "")
        return {k for k, rx in self._ATOM_RX.items() if rx.search(text)}

    _STOP = set("the a an of to and or this that it its you your on in for with from at as by be is are can may each one".split())

    def _words(self, card: dict) -> set[str]:
        text = re.sub(r"\([^)]*\)", "", card.get("oracle_text") or "").lower()
        for part in (card.get("name") or "").lower().split(" // "):
            text = text.replace(part, "")
        return {w for w in re.findall(r"[a-z+/\-{}0-9]+", text) if w not in self._STOP and len(w) > 1}

    def contains(self, c: dict, cx: dict) -> float:
        """Qué parte del texto de la que sale está también en la nueva (1 = hace todo lo que dice)."""
        w_in, w_out = self._words(c), self._words(cx)
        return len(w_out & w_in) / len(w_out) if w_out else 0.0

    # Palabras que limpian el alcance: si la nueva las tiene y la que sale no, la nueva hace menos (no es mejora)
    _NARROW = re.compile(r"\bnon(?:creature|artifact|land|black|white|blue|red|green|token|legendary)\b|instant or sorcery|"
                         r"enchantment, instant|with mana value|power \d+ or (?:greater|less)|toughness \d+ or|\bunless\b|"
                         r"\btapped creature|\battacking\b|\bblocking\b|that attacked|activate only|once each turn|"
                         r"\bcreature spell\b|\bnoncommander\b", re.I)

    def narrower(self, c: dict, cx: dict) -> bool:
        clean = lambda t: re.sub(r"\([^)]*\)", "", t or "")
        n_in = {m.lower() for m in self._NARROW.findall(clean(c.get("oracle_text")))}
        n_out = {m.lower() for m in self._NARROW.findall(clean(cx.get("oracle_text")))}
        return bool(n_in - n_out)

    def direct_reasons(self, name: str, x: str, deck: Deck) -> tuple[float, list[str]] | None:
        """¿`name` hace lo mismo que `x` y además es mejor? Devuelve (bono, motivos) o None."""
        c, cx = self.ctx.cards.get(name), self.ctx.cards.get(x)
        if not c or not cx:
            return None
        r_in, r_out = set(self.roles(name)), set(self.roles(x))
        if not r_out or not r_out <= r_in:
            return None                     # no cumple todas las tareas de la que sale
        t_in, t_out = self._tags_of(name), self._tags_of(x)
        if not t_out <= t_in:
            return None                     # la que sale hace algo (etiqueta) que la nueva no
        a_in, a_out = self._atoms(c), self._atoms(cx)
        if not a_out or not a_out <= a_in:
            return None                     # no hace todo lo que hace la que sale
        if self.narrower(c, cx):
            return None                     # la nueva tiene restricciones que la que sale no tiene
        if self.contains(c, cx) < 0.6:
            return None                     # el texto de la que sale no está en la nueva: hacen cosas distintas
        if self._family(c) != self._family(cx):
            return None                     # otro tipo de carta (criatura, hechizo, permanente…): no es «lo mismo»
        if self._odd_cost(c) or self._odd_cost(cx):
            return None
        cmc_in, cmc_out = c.get("cmc") or 0, cx.get("cmc") or 0
        if cmc_in > cmc_out:
            return None
        bonus, why = 0.0, []
        if cmc_in < cmc_out:
            d = cmc_out - cmc_in
            bonus += 8 * d
            why.append(f"hace lo mismo por {d:g} menos de maná")
        extra_roles = sorted(r_in - r_out)
        if extra_roles:
            bonus += 10 * len(extra_roles)
            why.append("además " + ", ".join(ROLE_LABELS.get(r, r) for r in extra_roles))
        extra_strat = sorted((t_in - t_out) & (deck.strategy_tags | deck.commander_tags | commander_match(t_in, deck.commander_tags)))
        if extra_strat:
            bonus += 10 * len(extra_strat)
            why.append("además " + ", ".join(TAG_LABELS[t] for t in extra_strat) + " (estrategia del mazo)")
        if self._fast(c) and not self._fast(cx):
            bonus += 5
            why.append("es instantáneo")
        if not why:
            return None
        return bonus, why

    def direct(self, target: Deck, owned: set[str], pool: list[str]) -> list[dict]:
        """Mejoras directas carta por carta (ver `direct.py`). Las de confianza «revisar» van al final."""
        deck_cards = [self.ctx.cards[n] for n in target.cards if n in self.ctx.cards]
        found: dict[str, dict] = {}
        for name in owned:
            card = self.ctx.cards.get(name)
            if not card or name in self.ctx.disliked or name in target.cards or name in target.commanders:
                continue
            if not _legal(card, target) or card.get("is_land") or not direct_mod.category(card) or self._over_budget(name, target):
                continue
            if card.get("game_changer") and not self._gc_fits(name, target):
                continue
            if target.bracket <= 3 and self._completes_two_card_combo(name, target):
                continue
            t_in = self.terms(name, target)
            best = None
            for x in pool:
                if (name, x) in self.ctx.direct_rejects:
                    continue
                r = direct_mod.compare(card, self.ctx.cards.get(x) or {}, deck_cards, target.identity,
                                       plan_mod.ignored_drawbacks(target.plan))
                if not r:
                    continue
                t_out = self.terms(x, target)
                # Con este comandante la que sale se juega mucho más: señal fuerte en contra
                if t_out["edhrec"] and t_out["inclusion"] >= max(5.0, 2 * t_in["inclusion"]):
                    continue
                bal = self.balance(target, name, x)
                if bal["worse"]:
                    continue
                penalty = 8 * self.ctx.reject_cats.get(r["category"], 0)
                gain = round(self._weight(target) * (r["bonus"] + 0.3 * (t_in["core"] - t_out["core"]) + bal["value"] - penalty), 2)
                if gain < self.min_gain:
                    continue
                if not best or gain > best["gain"]:
                    best = {"x": x, "t_out": t_out, "bal": bal, "gain": gain, **r}
            if best:
                d = self._detail(name, target, t_in, best, [])
                d.update({"priority": 2 if best["confidence"] == "alta" else 4, "kind": "directa", "kind_label": "Mejora directa",
                          "kind_roles": [], "direct": best["why"], "confidence": best["confidence"], "direct_category": best["category"],
                          "conf": "fuerte" if best["confidence"] == "alta" else "dudosa"})
                d["reasons"] = [{"text": w, "ok": True} for w in best["why"]][:2]
                d["explain"]["in"] = [f"frente a {best['x']}: " + " · ".join(best["why"])] + d["explain"]["in"]
                d["calc"] = f"{self._weight(target):g} × (mejora directa + 0,3 × diferencia de valor + balance {best['bal']['value']:g})"
                found[name] = d
        return sorted(found.values(), key=lambda s: (s["confidence"] != "alta", -s["gain"]))

    # --- mejora de tierra --------------------------------------------------------------
    LANDS_PER_DECK = 3

    def land_upgrades(self, target: Deck, owned: set[str]) -> list[dict]:
        """Tierra por tierra: una tierra disponible mejor que una del mazo (más colores útiles o entra enderezada).
        No cambia la cantidad de tierras ni las funciones."""
        if not hasattr(self, "land_log"):
            self.land_log = []
        extra = self._name_lands(target, owned) if (target.name_lands or target.landfall) else []
        colors = set(target.identity)
        if len(colors) < 2:
            return extra
        found = self._land_upgrades_colors(target, owned)
        if target.name_lands:      # nombre nuevo también suma en las mejoras por colores (sale una básica repetida)
            for d in found:
                if (d.get("out") or {}).get("name") in BASIC_LANDS:
                    d["gain"] = round(d["gain"] + self._weight(target) * 10, 2)
                    d["reasons"] = [{"text": "nombre nuevo: suma para el comandante (tierras con nombre distinto)", "ok": True}] + d["reasons"][:2]
        have = {d["card"]: d for d in found}
        for d in extra:
            if d["card"] not in have or d["gain"] > have[d["card"]]["gain"]:
                have[d["card"]] = d
        return sorted(have.values(), key=lambda s: -s["gain"])

    _FETCH = re.compile(r"sacrifice[^.]*?(?::|\.)[^.]*search(?:es)? (?:their|your) library for (?:a|an|up to \w+) [^.]*(?:land|basic [^.]*card)", re.I)

    def _name_lands(self, target: Deck, owned: set[str]) -> list[dict]:
        """Mazos que cuentan tierras con nombre distinto (Spock) o de landfall: una básica repetida sale y entra una
        tierra con nombre nuevo (+10) o una que se sacrifica para buscar otra (+8: dispara landfall dos veces)."""
        cards = self.ctx.cards
        basics = sorted(((q, n) for n, q in target.cards.items() if n in BASIC_LANDS), reverse=True)
        n_basics = sum(q for q, _ in basics)
        if not basics or basics[0][0] < 2 or n_basics <= 8:
            return []                                   # quedan pocas básicas para buscar con fetch/Cultivate
        out_basic = basics[0][1]
        colors = set(target.identity)
        types = {b: sum(q for n, q in target.cards.items() if b in ((cards.get(n) or {}).get("type_line") or n))
                 for b in lands_mod.BASIC_TYPES}
        found = []
        for name in owned:
            c = cards.get(name)
            if not c or not c.get("is_land") or name in target.cards or name in BASIC_LANDS or name in self.ctx.disliked \
                    or name in target.removed \
                    or not _legal(c, target) or self._over_budget(name, target) or (name, out_basic) in self.ctx.direct_rejects:
                continue
            text = c.get("oracle_text") or ""
            fetch = bool(self._FETCH.search(text))
            u = lands_mod.useful(c.get("produced_mana"), target.identity)
            tr, why_t = lands_mod.tier(text, types, n_basics)
            if not fetch and (not u or tr > 2 or lands_mod.bad(text)):
                continue                                # sin colores del mazo, lenta o con desventaja (y no busca tierra)
            score, why = 0.0, []
            if target.name_lands:
                score += 10
                why.append("nombre nuevo: suma para el comandante (tierras con nombre distinto)")
            if fetch and target.landfall:
                score += 8
                why.append("se sacrifica y busca otra tierra: landfall dos veces")
            if len(u) >= 2:
                score += 4
                why.append(f"da {''.join(sorted(u, key='WUBRG'.index))}")
            score -= 3 * (tr - 1) if not fetch else 0
            if score <= 0:
                continue
            t_in = self.terms(name, target)
            gain = round(self._weight(target) * score, 2)
            if gain < self.min_gain:
                continue
            t_out = self.terms(out_basic, target)
            pick = {"x": out_basic, "t_out": t_out, "bal": {"value": 0.0, "worse": [], "changes": []}, "gain": gain}
            alts = [{"x": n, "t_out": self.terms(n, target), "bal": {"value": 0.0, "worse": [], "changes": []}, "gain": gain}
                    for q, n in basics[1:] if q >= 2][:2]
            d = self._detail(name, target, t_in, pick, alts)
            self._land_donors(d, name, gain)
            inv = self.ctx.inventory.get(name) or {}
            if not inv.get("free_qty") and not any(x["allowed"] for x in d.get("donors", [])):
                continue
            d.update({"priority": 2, "kind": "tierra", "kind_label": "Mejora de tierra", "kind_roles": [],
                      "direct": why, "confidence": "alta", "direct_category": "land", "conf": "buena"})
            d["reasons"] = [{"text": w, "ok": True} for w in why][:3]
            d["explain"]["in"] = [f"frente a {out_basic}: " + " · ".join(why)] + d["explain"]["in"]
            d["calc"] = f"{self._weight(target):g} × (10 nombre nuevo + 8 fetch en landfall + 4 si da 2 colores − 3 × lentitud)"
            found.append(d)
        return sorted(found, key=lambda s: -s["gain"])

    def _land_upgrades_colors(self, target: Deck, owned: set[str]) -> list[dict]:
        colors = set(target.identity)
        cards = self.ctx.cards
        basic_types = {b: sum(q for n, q in target.cards.items() if b in ((cards.get(n) or {}).get("type_line") or n))
                       for b in lands_mod.BASIC_TYPES}
        basics = sum(q for n, q in target.cards.items() if n in BASIC_LANDS)
        # Tierras del mazo que pueden salir: básicas (la del color con más copias) y no básicas no elegidas a propósito
        outs = []
        # Cada básica de los colores del mazo con 2+ copias (la de más copias primero)
        by_color = sorted(((q, n) for n, q in target.cards.items() if n in BASIC_LANDS and lands_mod.BASIC_OF.get(n.replace("Snow-Covered ", "")) in colors), reverse=True)
        for q, n in by_color:
            if q >= 2:
                outs.append({"x": n, "tier": 1, "useful": {lands_mod.BASIC_OF[n.replace("Snow-Covered ", "")]}, "why": "básica", "q": q})
        for n in target.cards:
            c = cards.get(n)
            if n in BASIC_LANDS or not c or not c.get("is_land") or n in target.kept:
                continue
            if re.search(r"Artifact|Creature|Legendary", c.get("type_line") or ""):
                continue                                    # tierras artefacto/criatura/legendarias: su tipo puede importar
            if not lands_mod.useful(c.get("produced_mana"), target.identity) or not lands_mod.plain(c.get("oracle_text"), n):
                continue                                    # tierras utilitarias (Reliquary Tower, Evolving Wilds…): no se tocan
            tr, why = lands_mod.tier(c.get("oracle_text"), basic_types, basics)
            outs.append({"x": n, "tier": tr, "useful": lands_mod.useful(c.get("produced_mana"), target.identity), "why": why})
        if not outs:
            return []
        found = []
        for name in owned:
            c = cards.get(name)
            if not c or not c.get("is_land") or name in target.cards or name in self.ctx.disliked or not _legal(c, target) \
                    or name in target.removed \
                    or self._over_budget(name, target):
                continue
            if lands_mod.bad(c.get("oracle_text")):
                continue
            u_in = lands_mod.useful(c.get("produced_mana"), target.identity)
            if len(u_in) < 2:
                continue
            t_in, why_in = lands_mod.tier(c.get("oracle_text"), basic_types, basics)
            if t_in > 2:
                continue                                    # solo tierras que entran enderezadas o con condición fácil
            options = []
            for o in outs:
                if (name, o["x"]) in self.ctx.direct_rejects:
                    continue
                more_cols = len(u_in) - len(o["useful"])
                faster = o["tier"] - t_in
                # Más colores (aunque entre con condición fácil) o mismos colores y entra antes
                if more_cols < 0 or not o["useful"] <= u_in or (more_cols == 0 and faster <= 0) or faster < -1:
                    continue
                score = 8 * more_cols + 6 * faster + (0.1 * o.get("q", 0))   # entre básicas, la de más copias
                options.append({**o, "score": score, "more": more_cols, "faster": faster})
            if not options:
                self.land_log.append(f"{target.name[:12]} · {name}: ninguna tierra peor para sacar")
                continue
            options.sort(key=lambda o: -o["score"])
            t_terms = self.terms(name, target)

            def core(o, t_o):
                return 0.0 if o["x"] in BASIC_LANDS else t_o["core"]

            def as_swap(o):
                t_o = self.terms(o["x"], target)
                g = round(self._weight(target) * (o["score"] + 0.3 * (t_terms["core"] - core(o, t_o))), 2)
                return {"x": o["x"], "t_out": t_o, "bal": {"value": 0.0, "worse": [], "changes": []}, "gain": g}
            best = options[0]
            t_out = self.terms(best["x"], target)
            gain = round(self._weight(target) * (best["score"] + 0.3 * (t_terms["core"] - core(best, t_out))), 2)
            if gain < self.min_gain:
                self.land_log.append(f"{target.name[:12]} · {name}: ganancia baja {gain} frente a {best['x']}")
                continue
            # Otras que pueden salir (para elegir): siempre al menos una básica si la hay
            rest = options[1:]
            alts = rest[:3]
            basic = next((o for o in rest if o["x"] in BASIC_LANDS), None)
            if basic and basic not in alts:
                alts = alts[:2] + [basic]
            why = []
            if best["more"] > 0:
                why.append(f"da {len(u_in)} colores del mazo ({''.join(sorted(u_in, key='WUBRG'.index))}) en vez de {len(best['useful'])}")
            if best["faster"] > 0:
                why.append(f"{why_in}; la que sale: {best['why']}")
            elif best["x"] in BASIC_LANDS:
                why.append(why_in)
            pick = {"x": best["x"], "t_out": t_out, "bal": {"value": 0.0, "worse": [], "changes": []}, "gain": gain}
            d = self._detail(name, target, t_terms, pick, [as_swap(o) for o in alts])
            self._land_donors(d, name, gain)
            inv = self.ctx.inventory.get(name) or {}
            if not inv.get("free_qty") and not any(x["allowed"] for x in d.get("donors", [])):
                self.land_log.append(f"{target.name[:12]} · {name}: sin copia libre ni mazo que la ceda "
                                     + "; ".join(f"{x['deck'][:12]}: {x['blocked']}" for x in d.get("donors", [])))
                continue                                    # no hay copia libre ni mazo que pueda cederla
            d.update({"priority": 2, "kind": "tierra", "kind_label": "Mejora de tierra", "kind_roles": [],
                      "direct": why, "confidence": "alta", "direct_category": "land", "conf": "buena"})
            d["reasons"] = [{"text": w, "ok": True} for w in why][:2]
            d["explain"]["in"] = [f"frente a {best['x']}: " + " · ".join(why)] + d["explain"]["in"]
            d["calc"] = f"{self._weight(target):g} × (8 × colores extra + 6 × entra antes + 0,3 × diferencia de valor)"
            found.append(d)
        return sorted(found, key=lambda s: -s["gain"])

    def _land_donors(self, d: dict, name: str, gain: float) -> None:
        """Una tierra que se mueve: el mazo que la cede recibe una básica, y pierde solo lo que vale esa tierra ahí
        (colores y si entra enderezada), no su porcentaje en EDHREC."""
        c = self.ctx.cards.get(name) or {}
        by_id = {x.id: x for x in self.decks}
        for don in d.get("donors", []):
            a = by_id.get(don["deck_id"])
            if not a or not self._can_donate(a, by_id[d["deck_id"]]):
                continue
            basics = [(q, n) for n, q in a.cards.items() if n in BASIC_LANDS]
            types = {b: sum(q for n, q in a.cards.items() if b in ((self.ctx.cards.get(n) or {}).get("type_line") or n))
                     for b in lands_mod.BASIC_TYPES}
            u = lands_mod.useful(c.get("produced_mana"), a.identity)
            tr, _ = lands_mod.tier(c.get("oracle_text"), types, sum(q for q, _ in basics))
            pick = sorted((q, n) for q, n in basics if lands_mod.BASIC_OF.get(n.replace("Snow-Covered ", "")) in (u or set(a.identity)))
            basic = pick[-1][1] if pick else next((b for b, col in lands_mod.BASIC_OF.items() if col in (u or set(a.identity))), "Wastes")
            base = max(0, 8 * (len(u) - 1) - 6 * (tr - 1))
            if a.name_lands:
                base += 10                      # pierde un nombre distinto (Spock)
            if a.landfall and self._FETCH.search(c.get("oracle_text") or ""):
                base += 8
            loss = round(don["weight"] * base * self._loss_factor(a), 2)
            net = round(gain - loss, 2)
            don.update({"loss": loss, "back": 0.0, "x_back": False, "balance": 0.0, "net": net, "basic_back": basic,
                        "allowed": net >= self.min_gain,
                        "blocked": None if net >= self.min_gain else f"{a.name} pierde casi lo mismo que gana {d['deck']}"})
        d.get("donors", []).sort(key=lambda x: (-x["allowed"], -x["net"]))

    KINDS = {0: ("falta", "Cubre lo que falta"), 1: ("sobra", "Baja lo que sobra"),
             2: ("mejora", "Mejora en la misma función"), 3: ("otra", "Mejora general")}

    def _kind(self, name: str, x: str | None, deck: Deck) -> tuple[int, list[str]]:
        """Qué hace el cambio por las funciones del mazo (para ordenar y etiquetar)."""
        have = self._roles_have.get(deck.id, {})
        r_in, r_out = set(self.roles(name)), set(self.roles(x) if x else [])
        fills = [r for r in r_in - r_out if r in deck.ranges and have.get(r, 0) < deck.ranges[r]["lo"]]
        if fills:
            return 0, fills
        trims = [r for r in r_out - r_in if r in deck.ranges and have.get(r, 0) > deck.ranges[r]["hi"]]
        if trims:
            return 1, trims
        if r_in and r_in <= r_out:
            return 2, sorted(r_in)
        return 3, []

    # --- explicación -------------------------------------------------------------
    def _why_in(self, t: dict, deck: Deck) -> list[str]:
        why = ["viene en el precon: su % de EDHREC no cuenta"] if t.get("precon_echo") else []
        if t.get("sink"):
            why.append(f"gasta el maná que sobra (X; +{t['sink']:g})")
        if t["edhrec"] and t["inclusion"] >= 1:
            why.append(f"la juega el {t['inclusion']:.0f} % de los mazos de {deck.commanders[0].split(',')[0]}")
        if t["synergy"] >= 10:
            why.append(f"sinergia alta con el comandante (+{t['synergy']:.0f})")
        for h in t["themes"][:2]:
            if h["inclusion"] >= 20:
                why.append(f"en el {h['inclusion']:.0f} % de los mazos {h['name']}")
        if t["strategy_tags"] and not any(h["inclusion"] >= 20 for h in t["themes"]):
            why.append("sirve a la estrategia del mazo: " + ", ".join(x["label"] for x in t["strategy_tags"]))
        if t["commander_tags"]:
            why.append("activa al comandante: " + ", ".join(x["label"] for x in t["commander_tags"]))
        return why

    def _why_out(self, x: str, t: dict, bal: dict, deck: Deck) -> list[str]:
        why = []
        if t.get("precon_echo"):
            why.append("viene en el precon: su % de EDHREC no cuenta")
        elif t["neutral"]:
            why.append("EDHREC no la registra con este comandante")
        elif t["inclusion"] < 15:
            why.append(f"poco jugada ({t['inclusion']:.0f} %)")
        if not t["strategy_tags"] and not any(h["inclusion"] >= 20 for h in t["themes"]) and t["strategy"] == 0:
            why.append("no sirve a la estrategia del mazo")
        if not t["commander_tags"]:
            why.append("no activa al comandante")
        for r in self.roles(x):
            rg = deck.ranges.get(r)
            have = self._roles_have.get(deck.id, {}).get(r, 0)
            if rg and have > rg["hi"]:
                why.append(f"sobra {ROLE_LABELS.get(r, r)} ({have}, rango {rg['lo']:g}–{rg['hi']:g})")
        return why

    @staticmethod
    def _bal_text(bal: dict) -> list[str]:
        out = []
        for c in bal["changes"]:
            rng = f"{c['lo']:g}–{c['hi']:g}"
            state = "dentro del rango" if c["lo"] <= c["after"] <= c["hi"] else ("bajo el rango" if c["after"] < c["lo"] else "sobre el rango")
            out.append(f"{c['label']}: {c['before']} → {c['after']} (rango {rng}, {state})")
        return out

    def _detail(self, name: str, target: Deck, t_in: dict, best: dict, alts: list[dict]) -> dict:
        x, t_out, bal, gain = best["x"], best["t_out"], best["bal"], best["gain"]
        w_b = self._weight(target)
        inv = self.ctx.inventory.get(name)
        if inv and inv.get("known") and inv.get("free_qty", 0) > 0:
            source = {"status": "copia_libre", "free_qty": inv["free_qty"]}
        elif inv and inv.get("known"):
            source = {"status": "sin_copia", "free_qty": 0}
        else:
            source = {"status": "preguntar", "free_qty": None}
        donors = []
        for a in self.decks:
            if a.id == target.id or name not in a.cards:
                continue
            w_a = self._weight(a)
            t_a = self.terms(name, a)
            # La que sale de B puede ir a A, solo si no le desordena las funciones a A.
            x_back = bool(x and x not in a.cards and _legal(self.ctx.cards.get(x), a))
            bal_a = self.balance(a, x if x_back else None, name)
            if x_back and bal_a["worse"]:
                x_back, bal_a = False, self.balance(a, None, name)
            loss = round(w_a * t_a["core"] * self._loss_factor(a), 2)
            back = round(w_a * self.terms(x, a)["core"] * self._loss_factor(a), 2) if x_back else 0.0
            bal_v = round(w_a * bal_a["value"], 2)
            net = round(gain - loss + back + bal_v, 2)
            allowed = self._can_donate(a, target) and name not in a.kept
            blocked = None if allowed else (f"{a.name} es intocable" if a.role == "intocable"
                                             else f"fijada en {a.name} (precon o «no la saques»)")
            if not allowed:
                pass
            elif bal_a["worse"] and a.role != "donante":
                allowed, blocked = False, f"{a.name} quedaría fuera de rango en " + ", ".join(ROLE_LABELS.get(r, r) for r in bal_a["worse"])
            elif net < self.min_gain:
                allowed, blocked = False, (f"{a.name} pierde más de lo que gana {target.name}" if net < 0
                                           else f"{a.name} pierde casi lo mismo que gana {target.name}")
            donors.append({"deck_id": a.id, "deck": a.name, "tier": a.tier, "weight": w_a,
                           "allowed": allowed, "blocked": blocked, "terms": t_a, "loss": loss,
                           "back": back, "x_back": x_back, "balance": bal_v, "balance_text": self._bal_text(bal_a), "net": net})
        donors.sort(key=lambda d: (-d["allowed"], -d["net"]))
        meta = self.ctx.edhrec_meta.get(target.slug, {})
        themes = []
        for t in target.themes:
            st = t["cards"].get(name)
            st_out = t["cards"].get(x) if x else None
            themes.append({"theme": t["theme"], "name": t["name"],
                           "inclusion": st["inclusion"] if st else None, "synergy": st["synergy"] if st else None,
                           "out_inclusion": st_out["inclusion"] if st_out else None})
        num = meta.get("num_decks", 0)
        role = t_in["deficit"]["role"] or next(iter(self.roles(name)), None)
        explain = {
            "in": self._why_in(t_in, target),
            "out": self._why_out(x, t_out, bal, target) if x else [],
            "balance": self._bal_text(bal),
        }
        pf = t_in.get("plan")
        if pf:
            conf = "fuerte" if pf["hit"] and gain >= 30 else ("dudosa" if not pf["hit"] and t_in["neutral"] else "buena")
        else:
            conf = ("fuerte" if t_in["edhrec"] and t_in["inclusion"] >= 20 else
                    "dudosa" if t_in["neutral"] and not t_in["strategy_tags"] and not t_in["commander_tags"] else "buena")
        reasons = [w for w in (pf["why"] if pf else []) if w["ok"]] + [{"text": w, "ok": True} for w in explain["in"]]
        reasons += [w for w in (pf["why"] if pf else []) if not w["ok"]]
        po = (t_out or {}).get("plan") if x else None
        reasons_out = ([{"text": po["off"], "ok": False}] if po and po["off"] else []) + \
                      [{"text": w, "ok": False} for w in explain["out"]]
        prio, kind_roles = self._kind(name, x, target)
        kind, kind_label = self.KINDS[prio]
        if prio == 0:
            reasons.insert(0, {"text": "cubre lo que falta: " + ", ".join(ROLE_LABELS.get(r, r) for r in kind_roles), "ok": True})
        elif prio == 1:
            reasons.insert(0, {"text": "baja lo que sobra: " + ", ".join(ROLE_LABELS.get(r, r) for r in kind_roles), "ok": True})
        detail = {
            "priority": prio, "kind": kind, "kind_label": kind_label, "conf": conf,
            "reasons": reasons[:3], "reasons_out": reasons_out[:3], "has_plan": bool(target.plan),
            "kind_roles": [ROLE_LABELS.get(r, r) for r in kind_roles],
            "roles_in": [ROLE_LABELS.get(r, r) for r in self.roles(name)],
            "card": name, "deck_id": target.id, "deck": target.name, "tier": target.tier, "weight": w_b,
            "role": role, "role_label": ROLE_LABELS.get(role, "Otra"),
            "in": t_in, "out": {"name": x, "terms": t_out} if x else None,
            "alternatives": [{"name": s["x"], "gain": s["gain"], "terms": s["t_out"], "balance_value": s["bal"]["value"],
                              "why": self._why_out(s["x"], s["t_out"], s["bal"], target),
                              "balance": self._bal_text(s["bal"])} for s in alts if s["x"]],
            "balance": bal, "explain": explain,
            "building": target.building, "deck_total": target.total,
            "gain": gain,
            "calc": f"{w_b:g} × ({t_in['core']:g} − {(t_out['core'] if t_out else 0):g} + balance {bal['value']:g})",
            "weights": {"inclusion": self.a, "synergy": self.b, "strategy": self.s_w, "commander": self.k_w,
                        "balance": self.c_w, "neutral": self.neutral, "role": self.r_w},
            "sample": {"num_decks": num, "small": num < SMALL_SAMPLE},
            "source": source, "buy": self.ctx.prices.get(name), "donors": donors, "themes": themes,
        }
        fp = json.dumps([name, target.id, x, gain, [d["net"] for d in donors]], sort_keys=True)
        detail["fingerprint"] = hashlib.sha1(fp.encode()).hexdigest()[:16]
        return detail
