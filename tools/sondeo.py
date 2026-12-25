"""Sondeo: traducciones del lote 31."""
import json, urllib.request
W="https://mtg-commander.parsiomnium.workers.dev"
for i in range(29,40):
    try: d=json.load(urllib.request.urlopen(urllib.request.Request(f"{W}/api/lotes/{i}",headers={"User-Agent":"mtg/1.0"}),timeout=30))
    except Exception: continue
    if "Lote 31" not in d["batch"].get("label",""): continue
    print("ID",i)
    for it in d["items"]:
        n=it.get("card_name") or it.get("name")
        if it["raw"]!=n: print("I",it["id"],it["raw"],"->",n,it["status"])
