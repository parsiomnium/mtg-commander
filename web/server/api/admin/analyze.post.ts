// «Actualizar análisis»: deja un pedido que el workflow «Análisis a pedido» toma en los próximos minutos.
export default defineEventHandler(async (event) => {
  await requireAdmin(event)
  const ts = nowIso()
  await run(event, "INSERT INTO settings (key, value) VALUES ('analysis_requested', ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value", ts)
  return { ok: true, requestedAt: ts }
})
