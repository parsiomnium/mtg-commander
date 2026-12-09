// «Actualizar análisis»: deja el pedido y, si la web tiene la clave GH_DISPATCH_TOKEN, le pide el análisis a GitHub al tiro.
export default defineEventHandler(async (event) => {
  await requireAdmin(event)
  return { ok: true, ...(await requestAnalysis(event)) }
})
