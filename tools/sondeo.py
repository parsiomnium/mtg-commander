"""Sondeo: forma real de la lista de precios de Card Kingdom para unas cartas."""
import json, urllib.request
req = urllib.request.Request("https://api.cardkingdom.com/api/v2/pricelist", headers={"User-Agent": "mtg/1.0"})
d = json.load(urllib.request.urlopen(req, timeout=180))
print("KEYS", list(d.keys()), "n", len(d.get("data", [])))
for it in d.get("data", []):
    if it.get("name") in ("Cloud, Planet's Champion", "Sephiroth, Planet's Heir", "Sol Ring"):
        print("ITEM", json.dumps(it, ensure_ascii=False))
