// Elimina un mazo y todo lo suyo (versiones, cartas, bitácora, partidas…). Sus cartas quedan libres en la colección.
export default defineEventHandler(async (event) => {
  const id = Number(getRouterParam(event, 'id'))
  await requireDeckOwner(event, id)
  await run(event, 'DELETE FROM decks WHERE id = ?', id)
  await requestAnalysis(event)
  return { ok: true }
})
