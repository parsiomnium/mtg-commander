"""Sondeo: mazo de Aloy completo."""
import json, urllib.request
get = lambda u: json.load(urllib.request.urlopen(urllib.request.Request("https://mtg-commander.parsiomnium.workers.dev" + u, headers={"User-Agent": "mtg/1.0"}), timeout=30))
d = next(x for x in get("/api/decks")["decks"] if x["name"].startswith("Aloy"))
r = get(f"/api/decks/{d['id']}")
print("D", json.dumps({k: r["deck"].get(k) for k in ("id","name","commanders","color_identity","bracket","notes")}, ensure_ascii=False))
for c in r["cards"]:
    print("K", c.get("quantity"), c["name"], "|", c.get("type_line"), "|", c.get("mana_cost"), "|", ",".join(c.get("roles") or []), "|", (c.get("oracle_text") or "")[:110].replace("\n"," "))
for x in r["analysis"]["roles"]: print("R", x["key"], x["have"], x["lo"], x["hi"])
print("T", json.dumps(r.get("themes") or r["analysis"].get("themes"), ensure_ascii=False)[:600])
