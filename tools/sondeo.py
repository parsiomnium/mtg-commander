"""Sondeo de fuentes externas (lo usa el workflow «Sondeo»): muestra la forma real de las respuestas."""
import json, time, urllib.parse, urllib.request

H = {"User-Agent": "mtg-commander/1.0", "Accept": "application/json"}
def get(url):
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=30))
    except Exception as e:  # noqa
        return {"error": str(e)}

# ¿Cómo encontrar el nombre en inglés desde el nombre impreso en español?
for name in ["Danzarina del averno", "Coleccionista de sanguijuelas", "Crítica fulminante", "Senda del Exterminador"]:
    for q in [f'!"{name}" lang:es', f'"{name}" lang:es', f'printed:"{name}"']:
        r = get("https://api.scryfall.com/cards/search?" + urllib.parse.urlencode({"q": q, "include_multilingual": "true", "unique": "prints"}))
        d = (r.get("data") or [{}])[0]
        print(f"{name!r:35} {q!r:55} -> {r.get('error') or r.get('details') or (d.get('name'), d.get('printed_name'), d.get('set'), d.get('lang'), r.get('total_cards'))}")
        time.sleep(0.15)
