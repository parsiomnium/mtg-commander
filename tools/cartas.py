"""Baja de Scryfall texto e imagen de una lista de cartas (una por línea en NOMBRES) y las deja en ./cartas."""
import json, os, time, urllib.error, urllib.parse, urllib.request

H = {"User-Agent": "mtg-commander/1.0", "Accept": "application/json"}
def fetch(url):
    for t in range(6):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=30).read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or t == 5:
                raise
            time.sleep(3 * (t + 1))
def get(url):
    return json.loads(fetch(url))

names = [n.strip() for n in os.environ["NOMBRES"].splitlines() if n.strip()]
os.makedirs("cartas/img", exist_ok=True)
out = []
for n in names:
    try:
        c = get("https://api.scryfall.com/cards/named?" + urllib.parse.urlencode({"fuzzy": n}))
    except Exception as e:  # noqa
        print("✗", n, e); out.append({"query": n, "error": str(e)}); time.sleep(0.4); continue
    face = (c.get("card_faces") or [c])[0]
    img = (c.get("image_uris") or face.get("image_uris") or {}).get("normal")
    text = c.get("oracle_text") or "\n//\n".join(f.get("oracle_text", "") for f in c.get("card_faces", []))
    slug = "".join(ch if ch.isalnum() else "-" for ch in c["name"].lower()).strip("-")[:60]
    if img:
        try:
            with open(f"cartas/img/{slug}.jpg", "wb") as f:
                f.write(fetch(img))
        except Exception as e:  # noqa
            print("sin imagen", n, e); slug = None
    out.append({"query": n, "name": c["name"], "mana": c.get("mana_cost") or face.get("mana_cost"), "type": c.get("type_line"),
                "text": text, "identity": "".join(c.get("color_identity", [])), "gc": c.get("game_changer", False), "img": slug})
    print("✓", c["name"]); time.sleep(0.4)
json.dump(out, open("cartas/cartas.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
