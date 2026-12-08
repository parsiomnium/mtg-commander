// Datos de una invitación pendiente (para la página /invitacion).
export default defineEventHandler(async (event) => {
  const u = await first<any>(event, 'SELECT name FROM users WHERE invite_token = ? AND pass_hash IS NULL', String(getQuery(event).t ?? ''))
  if (!u) throw createError({ statusCode: 404, statusMessage: 'La invitación no existe o ya se usó' })
  return { name: u.name }
})
