"""Sondeo: lotes 26-28 (qué nombre quedó por carta)."""
import json, urllib.request
W="https://mtg-commander.parsiomnium.workers.dev"
H={"User-Agent":"mtg/1.0"}
for i in range(20,45):
    try: d=json.load(urllib.request.urlopen(urllib.request.Request(f"{W}/api/lotes/{i}",headers=H),timeout=30))
    except Exception: continue
    lab=json.dumps(d)[:0]
    b=d.get("batch") or d.get("lote") or d
    label=b.get("label") if isinstance(b,dict) else ""
    if "Hobbit" not in json.dumps(d,ensure_ascii=False): continue
    print("L",i,label, list(d.keys()))
    for it in d.get("items",[]): print("I",i,it.get("id"),it.get("raw"),"->",it.get("card_name") or it.get("name"),it.get("status"))
