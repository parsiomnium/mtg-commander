// Invitar a una persona (solo la administradora): crea el perfil pendiente y devuelve el enlace de invitación.
export default defineEventHandler(async (event) => {
  await requireOwner(event)
  const { name } = await readBody<{ name: string }>(event)
  const clean = String(name ?? '').trim().slice(0, 40)
  if (!clean) throw createError({ statusCode: 400, statusMessage: 'Falta el nombre' })
  const n = await first<{ n: number }>(event, 'SELECT COUNT(*) AS n FROM users')
  if ((n?.n ?? 0) >= MAX_USERS) throw createError({ statusCode: 409, statusMessage: `Máximo ${MAX_USERS} perfiles` })
  const token = [...crypto.getRandomValues(new Uint8Array(18))].map(b => b.toString(16).padStart(2, '0')).join('')
  const slug = `pendiente-${token.slice(0, 8)}`
  await run(event, 'INSERT INTO users (slug, name, invite_token, created_at) VALUES (?,?,?,?)', slug, clean, token, nowIso())
  return { ok: true, path: `/invitacion?t=${token}` }
})
