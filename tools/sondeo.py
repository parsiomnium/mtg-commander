"""Sondeo: base de maná de Ingris y Kwia."""
import json, urllib.request
for d in (9, 1):
    r = json.load(urllib.request.urlopen(urllib.request.Request(f"https://mtg-commander.parsiomnium.workers.dev/api/decks/{d}", headers={"User-Agent": "mtg/1.0"}), timeout=30))
    mb = r["analysis"]["manaBase"]
    print("MB", d, mb.get("target"), mb.get("mulligans"), [(c["color"], c["sources"] + c["rocks"], c["need"], round(c["onTime"] or 0, 2), c["card"]) for c in mb["colors"]])
for p in ["/mazos/9?tab=partidas", "/mazos/9?tab=estrategia", "/mazos/9"]:
    try:
        x = urllib.request.urlopen(urllib.request.Request("https://mtg-commander.parsiomnium.workers.dev" + p, headers={"User-Agent": "mtg/1.0"}), timeout=30); print("PAG", p, x.status)
    except urllib.error.HTTPError as e: print("PAG", p, e.code)
