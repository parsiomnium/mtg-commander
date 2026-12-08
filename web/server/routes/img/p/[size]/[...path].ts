// Imagen de una impresión concreta (p. ej. tierras básicas de arte completo), con caché de Cloudflare.
// /img/p/<tamaño>/front/a/b/<id>.jpg  → https://cards.scryfall.io/<tamaño>/front/a/b/<id>.jpg
const SIZES = new Set(['small', 'normal', 'large', 'art_crop'])
const UA = 'mtg-commander-analyzer/1.0 (+https://github.com/parsiomnium/mtg-commander)'

export default defineEventHandler(async (event) => {
  const size = getRouterParam(event, 'size') ?? ''
  const path = getRouterParam(event, 'path') ?? ''
  if (!SIZES.has(size) || !/^front\/[0-9a-f]\/[0-9a-f]\/[0-9a-f-]{36}\.jpg$/.test(path)) throw createError({ statusCode: 404 })
  const cache = (globalThis as any).caches?.default as Cache | undefined
  const key = new Request(getRequestURL(event).toString())
  if (cache) {
    const hit = await cache.match(key)
    if (hit) return hit
  }
  const res = await fetch(`https://cards.scryfall.io/${size}/${path}`, { headers: { 'User-Agent': UA, Accept: 'image/*' } })
  if (!res.ok) throw createError({ statusCode: 502 })
  const body = await res.arrayBuffer()
  const headers = { 'Content-Type': res.headers.get('Content-Type') ?? 'image/jpeg', 'Cache-Control': 'public, max-age=31536000, immutable' }
  if (cache) {
    const put = cache.put(key, new Response(body, { headers }))
    const ctx = (event.context as any).cloudflare?.context
    if (ctx?.waitUntil) ctx.waitUntil(put)
    else await put
  }
  return new Response(body, { headers })
})
