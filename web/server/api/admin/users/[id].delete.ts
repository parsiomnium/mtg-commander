// Anular una invitación que aún no se usó (solo la administradora). Los perfiles activos no se borran desde aquí.
export default defineEventHandler(async (event) => {
  await requireOwner(event)
  await run(event, 'DELETE FROM users WHERE id = ? AND pass_hash IS NULL AND id <> 1', Number(getRouterParam(event, 'id')))
  return { ok: true }
})
