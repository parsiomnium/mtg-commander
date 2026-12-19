"""Sondeo: comandantes Simic."""
import json, urllib.request, urllib.parse
H={"User-Agent":"mtg/1.0","Accept":"application/json"}
def sf(q,lim=60):
    u="https://api.scryfall.com/cards/search?order=edhrec&q="+urllib.parse.quote(q); out=[]
    while u and len(out)<lim:
        d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30)); out+=d["data"]; u=d.get("next_page")
    return out
for c in sf("is:commander id=gu legal:commander",50):
    print("S", c.get("edhrec_rank"), c["name"], c.get("mana_cost"), "|", (c.get("oracle_text") or " // ".join(f.get("oracle_text","") for f in c.get("card_faces",[]))).replace("\n"," ")[:200])
for c in sf('name:"moon girl"',5): print("M", c["name"], c.get("mana_cost"), c.get("color_identity"), (c.get("oracle_text") or "")[:250].replace("\n"," "))
