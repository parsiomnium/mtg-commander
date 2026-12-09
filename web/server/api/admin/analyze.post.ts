// «Actualizar análisis»: deja el pedido y, si la web tiene la clave GH_DISPATCH_TOKEN, le pide el análisis a GitHub al tiro.
// Sin clave, el workflow «Análisis a pedido» lo toma en su próxima revisión.
export default defineEventHandler(async (event) => {
  await requireAdmin(event)
  const ts = nowIso()
  await run(event, "INSERT INTO settings (key, value) VALUES ('analysis_requested', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", ts)
  const token = envVar(event, 'GH_DISPATCH_TOKEN')
  let immediate = false
  if (token) {
    const res = await fetch('https://api.github.com/repos/parsiomnium/mtg-commander/actions/workflows/pedidos.yml/dispatches', {
      method: 'POST',
      headers: { 'Authorization': `Bearer ${token}`, 'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'mtg-commander' },
      body: JSON.stringify({ ref: 'main' }),
    })
    immediate = res.status === 204
    if (!immediate) console.error('GitHub dispatch', res.status, await res.text())
  }
  return { ok: true, requestedAt: ts, immediate }
})
