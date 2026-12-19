"""Capturas de todas las vistas de la web en celular y escritorio (lo usa el workflow «Capturas»).

Escribe capturas/<tamaño>-<vista>.png y capturas/indice.json con el orden y el título de cada vista.
"""
import json
import sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/")
# (id, título, ruta, acción opcional)
PAGES = [
    ("01-inicio", "Inicio · Mazos", "/", None),
    ("02-inicio-galeria", "Inicio · secundarios en galería", "/", "Galería"),
    ("03-mazo-analisis", "Mazo (Kwia) · Análisis", "/mazos/1", None),
    ("03b-mazo-revision", "Mazo (Lathril) · Revisión de Claude", "/mazos/2", None),
    ("04-mazo-funcion-abierta", "Mazo (Kwia) · opciones de una función", "/mazos/1", "fila:Robo"),
    ("05-mazo-sobran", "Mazo (Ingris, 110) · Análisis", "/mazos/9", None),
    ("06-mazo-estrategia", "Mazo (Ingris) · Estrategia", "/mazos/9?tab=estrategia", None),
    ("07-mazo-partidas", "Mazo (Kwia) · Partidas", "/mazos/1?tab=partidas", None),
    ("08-mazo-edhrec", "Mazo (Kwia) · EDHREC", "/mazos/1?tab=edhrec", None),
    ("08b-mazo-edhrec-ficha", "Mazo (Kwia) · EDHREC ficha", "/mazos/1?tab=edhrec", "uno:.tile-card .img"),
    ("09-mazo-cartas", "Mazo (Kwia) · Cartas", "/mazos/1?tab=cartas", None),
    ("09b-mazo-carta-grande", "Mazo (Kwia) · Carta en grande", "/mazos/1?tab=cartas", "click:.gopen"),
    ("10-mazo-bitacora", "Mazo (Kwia) · Bitácora", "/mazos/1?tab=bitacora", None),
    ("11-mazo-historial", "Mazo (Kwia) · Historial", "/mazos/1?tab=historial", None),
    ("12-mazo-actualizar", "Mazo · Actualizar lista", "/mazos/1/actualizar", None),
    ("13-sugerencias", "Sugerencias · Kwia", "/sugerencias?mazo=1", None),
    ("13b-sugerencias-abierta", "Sugerencias · Kwia, detalle abierto", "/sugerencias?mazo=1", 'uno:button[aria-label="Ver detalle"]'),
    ("14-sugerencias-plan", "Sugerencias · Ingris (con plan)", "/sugerencias?mazo=9", None),
    ("15-coleccion", "Colección · libres", "/coleccion", None),
    ("13c-sugerencias-ficha", "Sugerencias · ficha de carta", "/sugerencias", "uno:.clink"),
    ("05c-mazo-ficha-mana", "Mazo (Ingris) · ficha desde Avisos", "/mazos/9", "uno:.mcard"),
    ("20-como-funciona", "Cómo funciona", "/como-funciona", None),
    ("15c-coleccion-filtro-abierto", "Colección · menú de filtros abierto", "/coleccion", "uno:.ddb"),
    ("15d-coleccion-filtrada", "Colección · filtrada (robo + criatura)", "/coleccion?tab=todas&role=robo&type=criatura", None),
    ("15b-coleccion-mazos", "Colección · en mazos", "/coleccion?tab=en_mazos", None),
    ("16-compras", "Compras", "/compras", None),
    ("17-nuevo-mazo", "Agregar mazo", "/mazos/nuevo", None),
    ("18-ajustes", "Ajustes", "/ajustes", None),
    ("19-editar", "Entrar para editar", "/editar", None),
]
SIZES = [("movil", 390, 844, 2), ("escritorio", 1440, 900, 1)]
index = []

with sync_playwright() as p:
    b = p.chromium.launch()
    for size, w, h, scale in SIZES:
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=scale,
                            is_mobile=size == "movil", has_touch=size == "movil")
        for vid, title, path, action in PAGES:
            pg = ctx.new_page()
            # Errores del navegador (hidratación, JS): quedan en el log del workflow
            pg.on("pageerror", lambda e, v=vid, sz=size: print("ERROR JS", sz, v, e))
            pg.on("console", lambda m, v=vid, sz=size: m.type in ("error", "warning") and print("CONSOLA", m.type, sz, v, m.text[:300]))
            pg.goto(BASE + path, wait_until="networkidle", timeout=60000)
            pg.wait_for_timeout(1200)
            try:
                if action and action.startswith("click:"):
                    pg.locator(action[6:]).nth(3).click()
                    pg.wait_for_timeout(2000)
                elif action and action.startswith("uno:"):
                    pg.locator(action[4:]).locator("visible=true").first.click()
                    pg.wait_for_timeout(1200)
                elif action and action.startswith("fila:"):
                    pg.locator("tr.frow", has_text=action[5:]).first.click()
                    pg.wait_for_timeout(2500)
                elif action:
                    pg.get_by_role("radio", name=action).first.click()
                    pg.wait_for_timeout(1500)
            except Exception as e:  # noqa: BLE001
                print("acción falló", vid, size, e)
            # Carga perezosa de imágenes: recorre la página antes de capturar
            if not (action or "").startswith(("click:", "uno:")): pg.evaluate("""async () => { for (let y = 0; y < document.body.scrollHeight; y += 600) { window.scrollTo(0, y); await new Promise(r => setTimeout(r, 120)) } window.scrollTo(0, 0) }""")
            pg.wait_for_timeout(800)
            pg.screenshot(path=f"capturas/{size}-{vid}.png", full_page=True, type="png")
            height = pg.evaluate("document.documentElement.scrollHeight")
            index.append({"id": vid, "title": title, "path": path, "size": size, "width": w, "height": height, "scale": scale})
            print(size, vid, height)
            pg.close()
        ctx.close()
json.dump(index, open("capturas/indice.json", "w"), ensure_ascii=False, indent=1)
