export default defineEventHandler(async (event) => {
  await requireAdmin(event)
  await run(event, 'DELETE FROM journal WHERE id = ?', Number(getRouterParam(event, 'id')))
  return { ok: true }
})
