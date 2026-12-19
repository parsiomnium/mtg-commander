"""Sondeo: nombres en español de El Hobbit en Scryfall."""
import json, urllib.request, urllib.parse
H={"User-Agent":"mtg/1.0","Accept":"application/json"}
names=json.load(open("lotes/lote-028.json"))["items"]
for it in names:
    n=it["raw"]
    u="https://api.scryfall.com/cards/search?include_multilingual=true&q="+urllib.parse.quote(f'lang:es name:"{n}"')
    try:
        d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30)); print("OK",n,"->",d["data"][0]["name"])
    except Exception as e:
        u="https://api.scryfall.com/cards/search?include_multilingual=true&q="+urllib.parse.quote(f'lang:es set:hob name:"{n.split()[0]}"')
        try:
            d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30)); print("NO",n,"| parecidas:",[(c.get("printed_name"),c["name"]) for c in d["data"][:6]])
        except Exception as e2: print("NO",n,e2)
