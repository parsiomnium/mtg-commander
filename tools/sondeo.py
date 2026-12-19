"""Sondeo: lote 29 (qué nombre quedó por carta)."""
import json, urllib.request
W="https://mtg-commander.parsiomnium.workers.dev"
for i in (27,28,29,30):
    try: d=json.load(urllib.request.urlopen(urllib.request.Request(f"{W}/api/lotes/{i}",headers={"User-Agent":"mtg/1.0"}),timeout=30))
    except Exception: continue
    if "(4)" not in d["batch"].get("label",""): continue
    for it in d["items"]: print("I",it["raw"],"->",it.get("card_name") or it.get("name"),it["status"])
