"""Sondeo: nombre inglés de Janeway (TRK) y corrige el ítem del lote 30."""
import json, urllib.request, urllib.parse
W="https://mtg-commander.parsiomnium.workers.dev"
H={"User-Agent":"mtg/1.0","Accept":"application/json"}
q=urllib.parse.quote('Janeway game:paper')
d=json.load(urllib.request.urlopen(urllib.request.Request(f"https://api.scryfall.com/cards/search?q={q}&unique=cards",headers=H),timeout=30))
name=None
for c in d["data"]:
    print("C",c.get("printed_name"),"=",c["name"],c["set"])
    if any(w in c["name"].lower() for w in ("mirror","shatter","broken")): name=c["name"]
if name:
    r=urllib.request.Request(f"{W}/api/admin/lotes/29",data=json.dumps({"action":"item","itemId":2287,"name":name}).encode(),headers={**H,"Content-Type":"application/json"},method="POST")
    print("FIX",name,urllib.request.urlopen(r,timeout=30).read()[:200])
