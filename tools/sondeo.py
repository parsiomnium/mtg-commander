"""Sondeo: crear el mazo de Jace (lista armada por Claude con cartas libres) vía la web."""
import json, urllib.request
W="https://mtg-commander.parsiomnium.workers.dev"
body=json.dumps({"text":open("tools/jace.txt").read(),"note":"Lista armada por Claude con cartas libres (22-12-2026)"}).encode()
r=urllib.request.Request(f"{W}/api/admin/decks/save",data=body,headers={"User-Agent":"mtg/1.0","Content-Type":"application/json","Origin":W},method="POST")
try: print("R",urllib.request.urlopen(r,timeout=90).read().decode()[:800])
except Exception as e: print("R ERR",e,getattr(e,'read',lambda:b'')()[:500])
