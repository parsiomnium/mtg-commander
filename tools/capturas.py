"""Capturas de la web en celular y escritorio (lo usa el workflow «Capturas»)."""
import sys
from playwright.sync_api import sync_playwright

BASE = sys.argv[1].rstrip("/")
PAGES = [("inicio", "/"), ("mazo", "/mazos/1"), ("mazo-ingris", "/mazos/9"), ("mazo-estrategia", "/mazos/9?tab=estrategia"), ("mazo-partidas", "/mazos/1?tab=partidas"),
         ("mazo-cartas", "/mazos/1?tab=cartas"), ("sugerencias", "/sugerencias"), ("compras", "/compras"),
         ("coleccion", "/coleccion"), ("ajustes", "/ajustes")]
SIZES = [("movil", 390, 844, 3), ("escritorio", 1440, 900, 1)]

with sync_playwright() as p:
    b = p.chromium.launch()
    for size, w, h, scale in SIZES:
        ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=scale, is_mobile=size == "movil", has_touch=size == "movil")
        for name, path in PAGES:
            pg = ctx.new_page()
            pg.goto(BASE + path, wait_until="networkidle", timeout=60000)
            pg.wait_for_timeout(1500)
            over = pg.evaluate("""() => { const W = document.documentElement.clientWidth; const out = [];
              for (const el of document.querySelectorAll('body *')) { const r = el.getBoundingClientRect();
                if (r.right > W + 1 && r.width > 0 && getComputedStyle(el).position !== 'fixed') {
                  let p = el.parentElement, clipped = false;
                  while (p) { const o = getComputedStyle(p).overflowX; if (o === 'auto' || o === 'scroll' || o === 'hidden' || o === 'clip') { clipped = true; break } p = p.parentElement }
                  if (!clipped) out.push(el.tagName.toLowerCase() + '.' + [...el.classList].join('.') + ' ' + Math.round(r.right)) } }
              return { scrollW: document.documentElement.scrollWidth, W, over: out.slice(0, 15) } }""")
            print(size, name, over)
            pg.screenshot(path=f"capturas/{size}-{name}.png", full_page=True, type="png")
            # Secciones sueltas para revisar de cerca
            for h in ["Base de maná", "Combos (Commander Spellbook)"] if name == "mazo-ingris" else []:
                sec = pg.locator("section.card", has=pg.locator("h2", has_text=h)).first
                if sec.count():
                    sec.screenshot(path=f"capturas/{size}-{name}-{h.split()[0].lower()}.png")
            pg.close()
        ctx.close()
