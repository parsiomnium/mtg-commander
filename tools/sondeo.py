"""Sondeo: lote 30, qué quedó por revisar."""
import json, urllib.request
W="https://mtg-commander.parsiomnium.workers.dev"
for i in range(28,40):
    try: d=json.load(urllib.request.urlopen(urllib.request.Request(f"{W}/api/lotes/{i}",headers={"User-Agent":"mtg/1.0"}),timeout=30))
    except Exception: continue
    if "Lote 30" not in d["batch"].get("label",""): continue
    print("ID",i)
    for it in d["items"]:
        if it["status"]!="ok" or it["raw"] in ("Dime qué ves","Infiltración del Dominio","Replicador","Risa","Orión","Enfermería","Blastoneurona"): print("I",it["id"],it["raw"],"->",it.get("card_name") or it.get("name"),it["status"],it.get("options"))
