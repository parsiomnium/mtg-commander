// Imagen de una carta servida desde la caché de Cloudflare (se descarga de Scryfall solo la primera vez).
// /img/small/<oracle_id>  ·  tamaños: small (146×204), normal (488×680), art_crop
const SIZES = new Set(['small', 'normal', 'large', 'art_crop'])
const UA = 'mtg-commander-analyzer/1.0 (+https://github.com/parsiomnium/mtg-commander)'

export default defineEventHandler(async (event) => {
  const size = getRouterParam(event, 'size') ?? ''
  const id = getRouterParam(event, 'id') ?? ''
  if (!SIZES.has(size) || !/^[0-9a-f-]{36}$/.test(id)) throw createError({ statusCode: 404 })
  const cache = (globalThis as any).caches?.default as Cache | undefined
  const key = new Request(getRequestURL(event).toString())
  if (cache) {
    const hit = await cache.match(key)
    if (hit) return hit
  }
  const row = await first<{ image_url: string | null }>(event, 'SELECT image_url FROM cards WHERE oracle_id = ?', id)
  if (!row?.image_url) throw createError({ statusCode: 404 })
  const src = row.image_url.replace('/normal/', `/${size}/`)
  const res = await fetch(src, { headers: { 'User-Agent': UA, Accept: 'image/*' } })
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
