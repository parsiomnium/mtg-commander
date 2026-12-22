"""Sondeo: Jace, Multiverse Architect (Scryfall + EDHREC)."""
import json, urllib.request, urllib.parse
H={"User-Agent":"mtg/1.0","Accept":"application/json"}
g=lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=40))
c=g("https://api.scryfall.com/cards/named?exact="+urllib.parse.quote("Jace, Multiverse Architect"))
print("J",c["mana_cost"],c["type_line"],c["color_identity"],c["set_name"],"|",c.get("oracle_text","").replace("\n"," "))
try:
    e=g("https://json.edhrec.com/pages/commanders/jace-multiverse-architect.json")
    print("N",e.get("container",{}).get("json_dict",{}).get("card",{}).get("num_decks") or e.get("num_decks_avg"))
    for cl in e["container"]["json_dict"]["cardlists"]:
        print("H",cl.get("header"))
        for cv in cl["cardviews"][:40]:
            print("E",cl.get("tag"),"|",cv["name"],"|",round(100*cv.get("inclusion",0)/max(cv.get("potential_decks",1),1)),"|",round(100*cv.get("synergy",0)))
    for t in (e.get("panels",{}).get("taglinks") or [])[:15]: print("T",t.get("value"),t.get("count"))
except Exception as x: print("EERR",x)
