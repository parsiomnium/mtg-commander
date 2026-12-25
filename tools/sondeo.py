"""Sondeo: comandantes rojo/verde entre los lotes 30 y 31."""
import json, urllib.request, urllib.parse, time
W="https://mtg-commander.parsiomnium.workers.dev"
H={"User-Agent":"mtg/1.0","Accept":"application/json"}
names=set()
for i in range(28,40):
    try: d=json.load(urllib.request.urlopen(urllib.request.Request(f"{W}/api/lotes/{i}",headers=H),timeout=30))
    except Exception: continue
    lab=d["batch"].get("label","")
    if "Lote 30" in lab or "Lote 31" in lab:
        print("L",i,lab,d["batch"].get("status"))
        for it in d["items"]:
            n=it.get("card_name") or it.get("name")
            if n: names.add(n)
ids=[{"name":n} for n in sorted(names)]
for k in range(0,len(ids),70):
    r=urllib.request.Request("https://api.scryfall.com/cards/collection",data=json.dumps({"identifiers":ids[k:k+70]}).encode(),headers={**H,"Content-Type":"application/json"},method="POST")
    for c in json.load(urllib.request.urlopen(r,timeout=60))["data"]:
        ci=set(c.get("color_identity",[])); t=c.get("type_line",""); o=c.get("oracle_text") or " // ".join(f.get("oracle_text","") for f in c.get("card_faces",[]))
        cmd=("Legendary" in t and "Creature" in t) or "can be your commander" in o
        if cmd and ci and ci<= {"R","G"}:
            print("T",c["name"],"|",c.get("mana_cost"),"|",t,"|",c.get("power"),"/",c.get("toughness"),"|",o.replace("\n"," / ")[:400])
    time.sleep(0.2)
