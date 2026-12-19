"""Sondeo: opciones de una función."""
import json, urllib.request
r = urllib.request.urlopen(urllib.request.Request("https://mtg-commander.parsiomnium.workers.dev/api/decks/9/options?role=removal", headers={"User-Agent": "mtg/1.0"}), timeout=30)
d = json.load(r)
print("OPT", len(d["collection"]), len(d["options"]))
for o in d["collection"][:12]: print("COL", o["name"], o["free"], o["decks"], o["inclusion"])
