// Borra una partida anotada por error (la nota de la bitácora se mantiene).
export default defineEventHandler(async (event) => {
  const me = await requireAdmin(event)
  await run(event, 'DELETE FROM games WHERE id = ? AND deck_id IN (SELECT id FROM decks WHERE user_id = ?)', Number(getRouterParam(event, 'id')), me.id)
  return { ok: true }
})
