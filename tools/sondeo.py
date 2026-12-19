"""Sondeo: corrección por precon en cada mazo."""
import json, urllib.request
get = lambda u: json.load(urllib.request.urlopen(urllib.request.Request("https://mtg-commander.parsiomnium.workers.dev" + u, headers={"User-Agent": "mtg/1.0"}), timeout=30))
for d in get("/api/decks")["decks"]:
    try:
        r = get(f"/api/decks/{d['id']}")
    except Exception as e:
        print("ERR", d["name"], e); continue
    pa = r["analysis"].get("preconAdj")
    roles = {x["key"]: (x["have"], x["lo"], x["hi"], x["avg"]) for x in r["analysis"]["roles"]}
    print("PA", d["name"].split(",")[0], pa and (pa["name"], pa["share"], pa["raw"]), roles if pa else "")
