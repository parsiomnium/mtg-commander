"""Sondeo: revisiones vigentes por mazo."""
import json, urllib.request
W="https://mtg-commander.parsiomnium.workers.dev"
for d in (1,2,3,4,6,7,8,9,10,11,12,13,14,17):
    r=json.load(urllib.request.urlopen(urllib.request.Request(f"{W}/api/decks/{d}/review",headers={"User-Agent":"mtg/1.0"}),timeout=30))
    l=r.get("latest") or {}
    print("R",d,l.get("sourceKey") or l.get("source_key"),len(l.get("items",[])),"older",len(r.get("older",[])))
