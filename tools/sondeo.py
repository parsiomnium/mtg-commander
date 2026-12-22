"""Sondeo: EDHREC de Lightning, Army of One + funciones de Jace."""
import json, urllib.request
H={"User-Agent":"mtg/1.0","Accept":"application/json"}
g=lambda u: json.load(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=40))
try:
    e=g("https://json.edhrec.com/pages/commanders/lightning-army-of-one.json")
    print("N",e.get("num_decks_avg"), [t.get("value") for t in (e.get("panels",{}).get("taglinks") or [])[:10]])
    for cl in e["container"]["json_dict"]["cardlists"]:
        for cv in cl["cardviews"][:30]:
            pd=cv.get("potential_decks") or 0
            print("E",cl.get("tag"),"|",cv["name"],"|",round(100*cv.get("num_decks",0)/pd) if pd else "","|",round(100*cv.get("synergy",0)))
except Exception as x: print("EERR",x)
W="https://mtg-commander.parsiomnium.workers.dev"
r=g(W+"/api/decks/17"); a=r["analysis"]
print("J",r["deck"].get("total"),[(x["key"],x["have"],x["lo"],x["hi"]) for x in a["roles"]],[(c["color"],round(c.get("onTime",0)*100)) for c in a["manaBase"]["colors"]],a["manaBase"].get("lands"))
rv=g(W+"/api/decks/17/review"); print("RV",[(i["kind"],i["cardIn"],i["cardOut"],i["status"]) for i in rv["latest"]["items"] if i["kind"]!="nota"])
