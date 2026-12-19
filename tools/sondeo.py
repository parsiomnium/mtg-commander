"""Sondeo: scry.cl app.js rutas."""
import re, urllib.request
H={"User-Agent":"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
js=urllib.request.urlopen(urllib.request.Request("https://scry.cl/static/app.js?v=20261216offerpages",headers=H),timeout=30).read().decode("utf-8","replace")
for k in ["scryGoToCardPage","scryStartSearchByName"]:
    i=js.find(k+" ="); i = i if i>=0 else js.find(k)
    print("FN",k," ".join(js[i:i+1200].split()))
