"""Sondeo: comprueba que las páginas respondan."""
import urllib.request
for p in ["/mazos/9", "/mazos/9?tab=historial", "/compras", "/api/cards/info?name=Sol%20Ring"]:
    try:
        r = urllib.request.urlopen(urllib.request.Request("https://mtg-commander.parsiomnium.workers.dev" + p, headers={"User-Agent": "mtg/1.0"}), timeout=30)
        b = r.read()
        print("PAG", p, r.status, b[:160] if p.startswith("/api") else len(b))
    except urllib.error.HTTPError as e:
        print("PAG", p, e.code, e.read()[:300])
