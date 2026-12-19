"""Sondeo: texto de cartas (Scryfall) para armar mazos casuales."""
import json, time, urllib.request
H = {"User-Agent": "mtg/1.0", "Accept": "application/json", "Content-Type": "application/json"}
names = json.load(open("tools/sondeo_names.json"))
for i in range(0, len(names), 75):
    part = names[i:i+75]
    body = json.dumps({"identifiers": [{"name": n.split(" // ")[0]} for n in part]}).encode()
    d = json.load(urllib.request.urlopen(urllib.request.Request("https://api.scryfall.com/cards/collection", data=body, headers=H), timeout=60))
    for c in d.get("data", []):
        faces = c.get("card_faces") or [c]
        txt = " // ".join((f.get("oracle_text") or "") for f in faces).replace("\n", " ")
        print("O", json.dumps({"n": c["name"], "m": c.get("mana_cost") or faces[0].get("mana_cost"), "t": c.get("type_line"), "pt": f"{faces[0].get('power','')}/{faces[0].get('toughness','')}" if faces[0].get('power') else "", "x": txt[:300], "usd": (c.get("prices") or {}).get("usd")}, ensure_ascii=False))
    time.sleep(0.12)
