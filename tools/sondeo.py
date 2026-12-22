"""Sondeo: funciones y base de maná de todos los mazos (para revisión por área)."""
import json, urllib.request
W="https://mtg-commander.parsiomnium.workers.dev"
get=lambda u: json.load(urllib.request.urlopen(urllib.request.Request(W+u,headers={"User-Agent":"mtg/1.0"}),timeout=60))
ds=[]
for u in ("jaz","kshu"):
    try: ds+= [d for d in get(f"/api/decks?u={u}")["decks"] if d["id"] not in [x["id"] for x in ds]]
    except Exception as e: print("ERR",u,e)
for d in ds:
    r=get(f"/api/decks/{d['id']}?u=")
    a=r["analysis"]; mb=a.get("manaBase") or {}
    rv=get(f"/api/decks/{d['id']}/review")
    areas=sorted({i.get("area") for i in (rv.get("latest") or {}).get("items",[]) if i.get("area")})
    print("D",json.dumps({"id":d["id"],"name":d["name"],"total":r["deck"].get("total"),
      "roles":[(x["key"],x["have"],x["lo"],x["hi"],x.get("choice")) for x in a["roles"]],
      "mana":[(c["color"],c["sources"]+c.get("rocks",0),c.get("need"),round(c.get("onTime",0)*100) if c.get("card") else None,c.get("card")) for c in mb.get("colors",[])],
      "lands":(mb.get("lands"),mb.get("suggestedLands")),
      "review":(rv.get("latest") or {}).get("id"),"src":None,"areas":areas},ensure_ascii=False))
    rr=(rv.get("latest") or {})
