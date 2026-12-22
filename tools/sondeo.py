"""Sondeo: textos de cartas Reality Fracture del mazo de Jace."""
import json, urllib.request, urllib.parse
H={"User-Agent":"mtg/1.0","Accept":"application/json"}
for n in ["Way of the Mentor","Way of the Mind Sculptor","Protege's Awakening","Countersculpt","Fatehold Charm","Overlord of the Mistmoors","Transcendent Dragon","Emrakul, the Exigent Doom","The Lord of the Eagles","Nissa, Leyline Tamer","The Ur-Sphinx","Teferi's Reproach","Plan for All Outcomes"]:
    c=json.load(urllib.request.urlopen(urllib.request.Request("https://api.scryfall.com/cards/named?exact="+urllib.parse.quote(n),headers=H),timeout=30))
    t=c.get("oracle_text") or " // ".join(f.get("oracle_text","") for f in c.get("card_faces",[]))
    print("T",n,"|",c.get("mana_cost"),"|",t.replace("\n"," "))
