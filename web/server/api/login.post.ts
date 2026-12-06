// Entra con la clave de edición (secret CLAVE_EDICION en GitHub). { password } o { logout: true }
export default defineEventHandler(async (event) => {
  const body = await readBody<{ password?: string, logout?: boolean }>(event)
  if (body?.logout) {
    setEditCookie(event, null)
    return { ok: true }
  }
  if (!body?.password || !(await checkPassword(event, body.password))) {
    await new Promise(r => setTimeout(r, 1000)) // frena intentos repetidos
    throw createError({ statusCode: 401, statusMessage: 'Clave incorrecta' })
  }
  setEditCookie(event, await passwordToken(event))
  return { ok: true }
})
