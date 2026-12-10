// Orden de prioridad de los secundarios. { ids: [más prioridad → menos] }. Los que no vienen quedan sin orden.
export default defineEventHandler(async (event) => {
  const me = await requireAdmin(event)
  const body = await readBody<{ ids: number[] }>(event)
  const ids = [...new Set((body?.ids ?? []).map(Number).filter(Boolean))]
  for (const id of ids) await requireDeckOwner(event, id)
  await run(event, "UPDATE decks SET priority = NULL WHERE user_id = ? AND tier = 'secundario'", me.id)
  for (const [i, id] of ids.entries()) await run(event, 'UPDATE decks SET priority = ? WHERE id = ?', i + 1, id)
  return { ok: true }
})
