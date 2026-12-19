"""Sondeo: corregir un nombre del lote 28 (la web está abierta, sin clave)."""
import json, urllib.request
W="https://mtg-commander.parsiomnium.workers.dev"
body=json.dumps({"action":"item","itemId":2245,"name":"Velvetwing Butterflies"}).encode()
r=urllib.request.Request(f"{W}/api/admin/lotes/27",data=body,headers={"User-Agent":"mtg/1.0","Content-Type":"application/json","Origin":W},method="POST")
try: print("R",urllib.request.urlopen(r,timeout=60).read().decode()[:300])
except Exception as e: print("R ERR",e, getattr(e,'read',lambda:b'')()[:300])
d=json.load(urllib.request.urlopen(urllib.request.Request(f"{W}/api/lotes/27",headers={"User-Agent":"mtg/1.0"}),timeout=30))
print("I",[(i["raw"],i.get("card_name"),i["status"]) for i in d["items"] if i["id"]==2245])
