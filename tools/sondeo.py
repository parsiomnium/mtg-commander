"""Sondeo de fuentes externas (lo usa el workflow «Sondeo»): muestra la forma real de las respuestas."""
import urllib.request

# Error de /como-funciona (500): pedir JSON para ver el mensaje
for accept in ["application/json", "text/html"]:
    req = urllib.request.Request("https://mtg-commander.parsiomnium.workers.dev/como-funciona", headers={"User-Agent": "mtg-commander/1.0", "Accept": accept})
    try:
        r = urllib.request.urlopen(req, timeout=30)
        print(accept, r.status, r.read()[:600])
    except urllib.error.HTTPError as e:
        print(accept, e.code, e.read()[:3000])
