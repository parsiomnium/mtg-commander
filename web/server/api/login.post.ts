// Entrar con la clave de edición. { password }, { password, create: true } (solo si aún no hay clave) o { logout: true }
export default defineEventHandler(async (event) => {
  const body = await readBody<{ password?: string, create?: boolean, logout?: boolean }>(event)
  if (body?.logout) {
    setEditCookie(event, null)
    return { ok: true }
  }
  const password = body?.password ?? ''
  if (body?.create) {
    if (password.length < 8) throw createError({ statusCode: 400, statusMessage: 'La clave debe tener al menos 8 caracteres' })
    if (!(await createPassword(event, password))) throw createError({ statusCode: 409, statusMessage: 'Ya existe una clave' })
  } else if (!password || !(await checkPassword(event, password))) {
    await new Promise(r => setTimeout(r, 1000)) // frena intentos repetidos
    throw createError({ statusCode: 401, statusMessage: 'Clave incorrecta' })
  }
  setEditCookie(event, await passwordToken(event))
  return { ok: true }
})
