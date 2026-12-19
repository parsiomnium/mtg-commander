"""Sondeo: comandantes Simic/mono U/G de artefactos."""
import json, urllib.request, urllib.parse
H={"User-Agent":"mtg/1.0","Accept":"application/json"}
def sf(q):
    u="https://api.scryfall.com/cards/search?order=edhrec&q="+urllib.parse.quote(q)
    out=[]
    while u:
        d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30)); out+=d["data"]; u=d.get("next_page") if len(out)<60 else None
    return out
for c in sf("is:commander id<=GU -id:c (o:artifact or t:artifact) legal:commander")[:45]:
    print("S", c.get("edhrec_rank"), c["name"], c.get("mana_cost"), "|", (c.get("oracle_text") or "").replace("\n"," ")[:230])
w="https://mtg-commander.parsiomnium.workers.dev"
for n in ["Aloy, Savior of Meridian"]:
    c=json.load(urllib.request.urlopen(urllib.request.Request("https://api.scryfall.com/cards/named?exact="+urllib.parse.quote(n),headers=H)))
    print("A", c["mana_cost"], c["type_line"], c["oracle_text"].replace("\n"," "))
