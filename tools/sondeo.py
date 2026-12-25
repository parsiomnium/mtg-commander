"""Sondeo: pedir análisis de nuevo para Dal R'El (ya en formato Commander)."""
import json, urllib.request
W="https://mtg-commander.parsiomnium.workers.dev"
H={"User-Agent":"mtg/1.0","Content-Type":"application/json"}
r=urllib.request.Request(f"{W}/api/admin/decks/18",data=json.dumps({"role":"proyecto"}).encode(),headers=H,method="PATCH")
print("P",urllib.request.urlopen(r,timeout=30).read()[:100])
