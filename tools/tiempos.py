"""Mide cuánto tarda cada API y cada página (lo usa el workflow «Tiempos»)."""
import time, urllib.request
B = "https://mtg-commander.parsiomnium.workers.dev"
H = {"User-Agent": "Mozilla/5.0 (tiempos mtg-commander)"}
get = lambda p: urllib.request.urlopen(urllib.request.Request(B + p, headers=H), timeout=60)
ids = __import__("json").load(get("/api/decks"))["decks"]
d = ids[0]["id"] if ids else 1
paths = ["/api/me", "/api/decks", "/api/suggestions", "/api/news", "/api/collection", "/api/shopping", "/api/prefs",
         f"/api/decks/{d}", f"/api/decks/{d}/options?role=robo", "/", "/sugerencias", f"/mazos/{d}", "/coleccion", "/compras"]
for p in paths:
    ts = []
    for _ in range(3):
        t = time.time(); r = get(p); n = len(r.read()); ts.append(time.time() - t)
    st = r.headers.get("Server-Timing", "")
    print(f"{p:40s} {min(ts)*1000:6.0f} ms (máx {max(ts)*1000:5.0f})  {n/1024:7.1f} KB  | {st}")
