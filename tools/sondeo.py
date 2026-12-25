"""Sondeo: Dal R'El como proyecto y revisar cartas sin resolver."""
import json, urllib.request
W="https://mtg-commander.parsiomnium.workers.dev"
H={"User-Agent":"mtg/1.0","Content-Type":"application/json"}
r=urllib.request.Request(f"{W}/api/admin/decks/18",data=json.dumps({"role":"proyecto"}).encode(),headers=H,method="PATCH")
print("P",urllib.request.urlopen(r,timeout=30).read()[:100])
d=json.load(urllib.request.urlopen(urllib.request.Request(f"{W}/api/decks/18",headers=H),timeout=30))
dk=d.get("deck",d); print("D",dk.get("name"),dk.get("role"),dk.get("colorIdentity") or dk.get("color_identity"))
cards=d.get("cards") or []
print("N",len(cards),sum(c.get("quantity",1) for c in cards))
for c in cards:
    if not (c.get("typeLine") or c.get("type_line")): print("X",c.get("name"))
