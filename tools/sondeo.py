"""Sondeo: textos completos de cartas de Jace."""
import json, urllib.request, urllib.parse, time
H={"User-Agent":"mtg/1.0","Accept":"application/json"}
for n in ["Jace, Multiverse Architect","Way of the Pyromancer","Way of the Cryomancer","Way of the Deathbringer","Way of the Warlord","Way of the Mind Sculptor","Way of the Necromancer","Theorist's Proxy","Plan for All Outcomes","Dreadhorde Invasion","Skrelv's Hive","Venser, Fervent Forger","The Ur-Sphinx","Mindseeker Oculus","Campus Crier","Inspired Tethermage","Synthetic Destiny","Proteus Staff","Kher Keep"]:
    c=json.load(urllib.request.urlopen(urllib.request.Request("https://api.scryfall.com/cards/named?exact="+urllib.parse.quote(n),headers=H),timeout=30))
    t=c.get("oracle_text") or " // ".join(f.get("oracle_text","") for f in c.get("card_faces",[]))
    print("T",n,"|",c.get("mana_cost"),"|",t.replace("\n"," / "))
    time.sleep(0.12)
