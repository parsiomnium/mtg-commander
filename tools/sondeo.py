"""Sondeo de fuentes externas (lo usa el workflow «Sondeo»): muestra la forma real de las respuestas."""
import json
import urllib.request

body = {"commanders": [{"card": "Kwia Vigorbloom", "quantity": 1}],
        "main": [{"card": c, "quantity": 1} for c in ["Aetherflux Reservoir", "Soul Warden", "Flickering Hound", "Verdant Sun's Avatar", "Sol Ring"]]}
req = urllib.request.Request("https://backend.commanderspellbook.com/find-my-combos", data=json.dumps(body).encode(),
                             headers={"Content-Type": "application/json", "User-Agent": "mtg-commander/1.0", "Accept": "application/json"})
res = json.load(urllib.request.urlopen(req, timeout=60))
results = res.get("results", res)
print("CLAVES results:", list(results.keys()))
for key in ("included", "almostIncluded", "almost_included"):
    for v in (results.get(key) or [])[:1]:
        print("\n==", key, "claves variante:", sorted(v.keys()))
        for k in sorted(v.keys()):
            val = v[k]
            if k in ("uses", "requires", "produces", "includes") and isinstance(val, list):
                print(f"  {k}[0] claves:", sorted(val[0].keys()) if val else None)
                print(f"  {k}[0]:", json.dumps(val[0], ensure_ascii=False)[:700] if val else None)
            else:
                print(f"  {k}:", json.dumps(val, ensure_ascii=False)[:500])
