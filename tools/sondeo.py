"""Sondeo: textos de cartas candidatas para Jace."""
import json, urllib.request, urllib.parse
H={"User-Agent":"mtg/1.0","Accept":"application/json"}
for n in ["Kher Keep","Proteus Staff","Synthetic Destiny","Grand Crescendo","Hexhaven Battalion","Ajani's Response"]:
    c=json.load(urllib.request.urlopen(urllib.request.Request("https://api.scryfall.com/cards/named?exact="+urllib.parse.quote(n),headers=H),timeout=30))
    print("T",n,"|",c.get("mana_cost"),"|",(c.get("oracle_text") or "").replace("\n"," "))
