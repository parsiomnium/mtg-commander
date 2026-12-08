// Aceptar una invitación: { token, name, slug, password }. Crea la clave del perfil y abre la sesión.
export default defineEventHandler(async (event) => {
  const b = await readBody<{ token: string, name?: string, slug: string, password: string }>(event)
  const u = await first<any>(event, 'SELECT * FROM users WHERE invite_token = ? AND pass_hash IS NULL', String(b?.token ?? ''))
  if (!u) throw createError({ statusCode: 404, statusMessage: 'La invitación no existe o ya se usó' })
  const slug = String(b.slug ?? '').trim().toLowerCase()
  if (!/^[a-z0-9][a-z0-9-]{1,23}$/.test(slug) || slug.startsWith('pendiente')) throw createError({ statusCode: 400, statusMessage: 'Usa 2 a 24 letras minúsculas, números o guiones' })
  if (await first(event, 'SELECT id FROM users WHERE slug = ? AND id <> ?', slug, u.id)) throw createError({ statusCode: 409, statusMessage: 'Ese nombre corto ya está tomado' })
  if (String(b.password ?? '').length < 8) throw createError({ statusCode: 400, statusMessage: 'La clave debe tener al menos 8 caracteres' })
  const { salt, hash } = await hashPassword(b.password)
  const name = String(b.name ?? '').trim().slice(0, 40) || u.name
  await run(event, 'UPDATE users SET slug = ?, name = ?, pass_salt = ?, pass_hash = ?, invite_token = NULL WHERE id = ?', slug, name, salt, hash, u.id)
  await setSession(event, { ...u, slug, name, pass_hash: hash })
  return { ok: true, slug }
})
