// Borra una partida anotada por error (la nota de la bitácora se mantiene).
export default defineEventHandler(async (event) => {
  await requireAdmin(event)
  await run(event, 'DELETE FROM games WHERE id = ? AND deck_id IN (SELECT id FROM decks)', Number(getRouterParam(event, 'id')))
  return { ok: true }
})
