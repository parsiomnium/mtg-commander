"""Sondeo: cartas sobre US$10 por mazo."""
import json, urllib.request
get = lambda u: json.load(urllib.request.urlopen(urllib.request.Request("https://mtg-commander.parsiomnium.workers.dev" + u, headers={"User-Agent": "mtg/1.0"}), timeout=30))
for d in get("/api/decks")["decks"]:
    r = get(f"/api/decks/{d['id']}")
    over = sorted([(c["name"], c["usd"]) for c in r["cards"] if (c.get("usd") or 0) > 10], key=lambda x: -x[1])
    print("BUD", d["name"].split(",")[0], len(over), over[:6])
x = urllib.request.urlopen(urllib.request.Request("https://mtg-commander.parsiomnium.workers.dev/mazos/9?tab=cartas", headers={"User-Agent": "mtg/1.0"}), timeout=30); print("PAG", x.status)
