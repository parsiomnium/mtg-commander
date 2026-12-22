"""Sondeo: verificar mazo 17 y pedir análisis."""
import json, urllib.request
W="https://mtg-commander.parsiomnium.workers.dev"
r=json.load(urllib.request.urlopen(urllib.request.Request(f"{W}/api/decks/17",headers={"User-Agent":"mtg/1.0"}),timeout=60))
print("R", r["deck"]["name"], r["deck"].get("total"), r["deck"].get("color_identity"))
q=urllib.request.Request(f"{W}/api/admin/analyze",data=b"{}",headers={"User-Agent":"mtg/1.0","Content-Type":"application/json","Origin":W},method="POST")
try: print("R", urllib.request.urlopen(q,timeout=60).read().decode()[:200])
except Exception as e: print("R ERR", e)
