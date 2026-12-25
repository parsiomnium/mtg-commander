"""Sondeo: Oloro a bracket objetivo 3."""
import json, urllib.request
W="https://mtg-commander.parsiomnium.workers.dev"
r=urllib.request.Request(f"{W}/api/admin/decks/3",data=json.dumps({"targetBracket":3}).encode(),headers={"User-Agent":"mtg/1.0","Content-Type":"application/json"},method="PATCH")
print("P",urllib.request.urlopen(r,timeout=30).read()[:200])
d=json.load(urllib.request.urlopen(urllib.request.Request(f"{W}/api/decks/3",headers={"User-Agent":"mtg/1.0"}),timeout=30))
dk=d.get("deck",d); print("B",dk.get("targetBracket") or dk.get("target_bracket"))
