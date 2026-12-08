// Entrar a un perfil: { userId, password } · salir: { logout: true }
export default defineEventHandler(async (event) => {
  const body = await readBody<{ userId?: number, password?: string, logout?: boolean, create?: boolean }>(event)
  if (body?.logout) {
    await setSession(event, null)
    return { ok: true }
  }
  if (body?.create && Number(body.userId) === 1 && String(body.password ?? '').length >= 8) {
    const created = await createFirstPassword(event, body.password!)
    if (created) { await setSession(event, created); return { ok: true, slug: created.slug } }
  }
  const u = body?.userId && body.password ? await checkUserPassword(event, Number(body.userId), body.password) : null
  if (!u) {
    await new Promise(r => setTimeout(r, 1000)) // frena intentos repetidos
    throw createError({ statusCode: 401, statusMessage: 'Clave incorrecta' })
  }
  await setSession(event, u)
  return { ok: true, slug: u.slug }
})
