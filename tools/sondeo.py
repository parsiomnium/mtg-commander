"""Sondeo: tierras que entran enderezadas con planeswalker."""
import json, urllib.request, urllib.parse
H={"User-Agent":"mtg/1.0","Accept":"application/json"}
q=urllib.parse.quote('t:land o:planeswalker -t:basic id<=wubr game:paper')
url=f"https://api.scryfall.com/cards/search?q={q}&order=released&dir=desc"
while url:
    d=json.load(urllib.request.urlopen(urllib.request.Request(url,headers=H),timeout=30))
    for c in d["data"]:
        print("T",c["name"],"|",c["set"],"|",c.get("color_identity"),"|",(c.get("oracle_text") or "").replace("\n"," / ")[:220])
    url=d.get("next_page")
