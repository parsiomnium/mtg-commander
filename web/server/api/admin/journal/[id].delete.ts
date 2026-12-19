export default defineEventHandler(async (event) => {
  await requireAdmin(event)
  await run(event, 'DELETE FROM journal WHERE id = ? AND deck_id IN (SELECT id FROM decks)', Number(getRouterParam(event, 'id')))
  return { ok: true }
})
