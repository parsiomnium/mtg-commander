"""Sondeo: cartas libres de la colección + legalidad por formato (Scryfall)."""
import json, time, urllib.request
H = {"User-Agent": "mtg/1.0", "Accept": "application/json"}
def get(u):
    return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=30))
W = "https://mtg-commander.parsiomnium.workers.dev"
cards = {}
for tab in ("libres", "en_mazos"):
    p = 1
    while True:
        r = get(f"{W}/api/collection?tab={tab}&sort=nombre&page={p}")
        for x in r["rows"]:
            c = cards.setdefault(x["name"], {"free": 0, "indeck": 0})
            c["free"] = x.get("free", 0); c["indeck"] = x.get("indeck", 0)
        if p >= r.get("pages", 1): break
        p += 1
print("NCARDS", len(cards))
names = list(cards)
for i in range(0, len(names), 75):
    body = json.dumps({"identifiers": [{"name": n.split(" // ")[0]} for n in names[i:i+75]]}).encode()
    req = urllib.request.Request("https://api.scryfall.com/cards/collection", data=body, headers={**H, "Content-Type": "application/json"})
    d = json.load(urllib.request.urlopen(req, timeout=60))
    for c in d.get("data", []):
        L = c.get("legalities", {})
        key = next((n for n in names[i:i+75] if n.split(" // ")[0].lower() == c["name"].split(" // ")[0].lower()), c["name"])
        cards.setdefault(key, {}).update({"t": c.get("type_line"), "ci": "".join(c.get("color_identity", [])), "cmc": c.get("cmc"), "r": c.get("rarity"),
            "L": "".join(k[0] for k, v in [("standard", L.get("standard")), ("pauper", L.get("pauper")), ("pioneer", L.get("pioneer")), ("modern", L.get("modern")), ("duel", L.get("duel")), ("legacy", L.get("legacy"))] if v in ("legal", "restricted")) if True else ""})
        cards[key]["Lk"] = {k: L.get(k) for k in ("standard", "pauper", "pioneer", "modern", "duel", "legacy")}
    time.sleep(0.12)
for n, c in cards.items():
    print("C", json.dumps({"n": n, **{k: v for k, v in c.items() if k != "L"}}, ensure_ascii=False))
