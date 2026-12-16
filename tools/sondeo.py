"""Sondeo de fuentes externas (workflow «Sondeo»): precios de cartas puntuales en Scryfall."""
import json, urllib.parse, urllib.request, time

def get(u):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "mtg-commander/1.0", "Accept": "application/json"}), timeout=30)
    return json.load(r)

usd = get("https://mindicador.cl/api/dolar")["serie"][0]["valor"]
print("DOLAR", usd)
QS = ['e:ltr t:basic is:fullart', 'e:mb2 !"Path to Exile"', 'e:m19 !"Ajani\'s Welcome"', 'e:mh1 !"Spore Frog"',
      'e:mh1 !"Nature\'s Chant"', 'e:mh1 !"Sling-Gang Lieutenant"', 'e:spm t:land -t:basic', '!"Bustling Cityscape"']
for q in QS:
    try:
        d = get("https://api.scryfall.com/cards/search?" + urllib.parse.urlencode({"q": q, "unique": "prints"}))
        for c in d["data"]:
            p = c["prices"]
            print("PRECIO", c["name"], c["set"], c["collector_number"], p.get("usd"), p.get("usd_foil"), (c.get("oracle_text") or "")[:60].replace("\n", " "))
    except Exception as e:
        print("ERR", q, e)
    time.sleep(0.2)
