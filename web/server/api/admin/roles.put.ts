// Corrección manual de las funciones de una carta (gana sobre las etiquetas de Scryfall). roles: null = quitar corrección.
export default defineEventHandler(async (event) => {
  await requireOwner(event) // corrige datos de cartas compartidos por todos
  const body = await readBody<{ card: string, roles: string[] | null }>(event)
  const ids = await resolveNames(event, [body.card])
  const oid = ids.get(body.card)
  if (!oid) throw createError({ statusCode: 404, statusMessage: 'Carta no encontrada' })
  const roles = body.roles === null ? null : JSON.stringify((body.roles ?? []).filter(r => (ROLE_KEYS as readonly string[]).includes(r)))
  await run(event, 'UPDATE cards SET roles_override = ? WHERE oracle_id = ?', roles, oid)
  return { ok: true }
})
