"""Motor de sugerencias: qué carta conviene agregar a cada mazo y de dónde sacarla.

Encaje(c, d) = a·inclusión + b·sinergia + g·déficit   (ver ficha del proyecto)
Ganancia     = w_B · (encaje(c, B) − encaje(x, B))   x = carta que sale de B
Origen       = copia libre > preguntar > comprar o mover (lado a lado, decide la usuaria)
Mover desde A: ganancia − w_A·encaje(c, A) + w_A·encaje(x, A) si x vuelve a A.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from .analysis import card_roles, role_counts
from .config import ROLE_LABELS, SMALL_SAMPLE
from .decklist import BASIC_LANDS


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


def _legal(card: dict | None, deck: Deck) -> bool:
    if not card or not card.get("legal_commander", 1):
        return False
    return set(card.get("color_identity", "")) <= set(deck.identity)


class Engine:
    def __init__(self, decks: list[Deck], ctx: Context):
        self.decks = decks
        self.ctx = ctx
        s = ctx.settings
        self.a, self.b, self.g = s["weight_inclusion"], s["weight_synergy"], s["weight_deficit"]
        self.tier_w = {"principal": s["tier_weight_principal"], "secundario": s["tier_weight_secundario"]}
        self.min_gain = s["min_gain"]
        self._roles_have: dict[int, dict[str, int]] = {}
        for d in decks:
            rows = [(n, q, ctx.cards.get(n)) for n, q in d.cards.items()]
            self._roles_have[d.id] = role_counts(rows)

    # --- piezas del puntaje -------------------------------------------------
    def terms(self, name: str, deck: Deck) -> dict:
        stats = self.ctx.edhrec.get(deck.slug or "", {}).get(name)
        inclusion = stats["inclusion"] if stats else 0.0
        synergy = stats["synergy"] if stats else 0.0
        avgs = self.ctx.edhrec_meta.get(deck.slug or "", {}).get("role_avgs", {})
        have = self._roles_have.get(deck.id, {})
        best = {"role": None, "have": None, "avg": None, "value": 0.0}
        for r in card_roles(self.ctx.cards.get(name)):
            avg = avgs.get(r)
            if not avg:
                continue
            value = max(0.0, min(1.0, (avg - have.get(r, 0)) / avg))
            if value > best["value"] or best["role"] is None:
                best = {"role": r, "have": have.get(r, 0), "avg": avg, "value": round(value, 3)}
        fit = self.a * inclusion + self.b * synergy + self.g * best["value"]
        return {"inclusion": inclusion, "synergy": synergy, "deficit": best,
                "fit": round(fit, 2), "edhrec": bool(stats)}

    def _weight(self, deck: Deck) -> float:
        return self.tier_w.get(deck.tier, 1.0)

    def _can_donate(self, donor: Deck, target: Deck) -> bool:
        return donor.tier != "principal" or target.tier == "principal"

    def _completes_two_card_combo(self, name: str, deck: Deck) -> bool:
        return any(c["missing"] == [name] and len(c["cards"]) == 2 for c in deck.combos_almost)

    def _gc_count(self, deck: Deck) -> int:
        return sum(1 for n in deck.cards if (self.ctx.cards.get(n) or {}).get("game_changer"))

    # --- sugerencias -----------------------------------------------------------
    def owned_names(self) -> set[str]:
        commanders = {c for d in self.decks for c in d.commanders}
        owned = {n for d in self.decks for n in d.cards}
        owned |= {n for n, inv in self.ctx.inventory.items() if inv.get("known") and inv.get("free_qty", 0) > 0}
        return owned - commanders - BASIC_LANDS

    def _out_candidate(self, name: str, deck: Deck) -> tuple[str | None, dict | None]:
        if deck.building:
            return None, None
        roles = set(card_roles(self.ctx.cards.get(name)))
        pool = []
        for x in deck.cards:
            cx = self.ctx.cards.get(x)
            if x in BASIC_LANDS or not cx or cx.get("is_land"):
                continue
            pool.append((x, self.terms(x, deck), set(card_roles(cx))))
        if not pool:
            return None, None
        same = [p for p in pool if p[2] & roles]
        x, t, _ = min(same or pool, key=lambda p: (p[1]["fit"], p[0]))
        return x, t

    def suggest(self, per_deck: int = 10, total: int = 60) -> list[dict]:
        out: list[dict] = []
        owned = self.owned_names()
        for target in self.decks:
            if not target.slug or target.slug not in self.ctx.edhrec:
                continue
            w_b = self._weight(target)
            found = []
            for name in owned:
                card = self.ctx.cards.get(name)
                if name in self.ctx.disliked:
                    continue
                if name in target.cards or name in target.commanders or not _legal(card, target):
                    continue
                if card.get("is_land"):
                    continue
                # Respeta el bracket en que se juega el mazo y no completa combos (no es su estilo).
                if card.get("game_changer") and (target.bracket <= 2 or (target.bracket == 3 and self._gc_count(target) >= 3)):
                    continue
                if target.bracket <= 3 and self._completes_two_card_combo(name, target):
                    continue
                t_in = self.terms(name, target)
                if not t_in["edhrec"]:
                    continue
                x, t_out = self._out_candidate(name, target)
                if x is None and not target.building:
                    continue
                out_fit = t_out["fit"] if t_out else 0.0
                gain = round(w_b * (t_in["fit"] - out_fit), 2)
                if gain < self.min_gain:
                    continue
                found.append(self._detail(name, target, w_b, t_in, x, t_out, gain))
            found.sort(key=lambda s: -s["gain"])
            out.extend(found[:per_deck])
        out.sort(key=lambda s: -s["gain"])
        return out[:total]

    def _detail(self, name, target, w_b, t_in, x, t_out, gain) -> dict:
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
            loss = round(w_a * t_a["fit"], 2)
            back = 0.0
            x_back = False
            if x and x not in a.cards and _legal(self.ctx.cards.get(x), a):
                back = round(w_a * self.terms(x, a)["fit"], 2)
                x_back = True
            donors.append({"deck_id": a.id, "deck": a.name, "tier": a.tier, "weight": w_a,
                           "allowed": self._can_donate(a, target), "terms": t_a, "loss": loss,
                           "back": back, "x_back": x_back, "net": round(gain - loss + back, 2)})
        donors.sort(key=lambda d: (-d["allowed"], -d["net"]))
        meta = self.ctx.edhrec_meta.get(target.slug, {})
        # Datos de las estrategias elegidas, al lado de los generales (no cambian el puntaje).
        themes = []
        for t in target.themes:
            st = t["cards"].get(name)
            st_out = t["cards"].get(x) if x else None
            themes.append({"theme": t["theme"], "name": t["name"],
                           "inclusion": st["inclusion"] if st else None, "synergy": st["synergy"] if st else None,
                           "out_inclusion": st_out["inclusion"] if st_out else None})
        num = meta.get("num_decks", 0)
        role = t_in["deficit"]["role"] or next(iter(card_roles(self.ctx.cards.get(name))), None)
        detail = {
            "card": name, "deck_id": target.id, "deck": target.name, "tier": target.tier, "weight": w_b,
            "role": role, "role_label": ROLE_LABELS.get(role, "Otra"),
            "in": t_in, "out": {"name": x, "terms": t_out} if x else None,
            "building": target.building, "deck_total": target.total,
            "gain": gain,
            "calc": f"{w_b:g} × ({t_in['fit']:g} − {(t_out['fit'] if t_out else 0):g})",
            "weights": {"inclusion": self.a, "synergy": self.b, "deficit": self.g},
            "sample": {"num_decks": num, "small": num < SMALL_SAMPLE},
            "source": source, "buy": self.ctx.prices.get(name), "donors": donors, "themes": themes,
        }
        fp = json.dumps([name, target.id, x, gain, [d["net"] for d in donors]], sort_keys=True)
        detail["fingerprint"] = hashlib.sha1(fp.encode()).hexdigest()[:16]
        return detail
