// Cambia nivel de prioridad, corrección de bracket o nombre de un mazo.
export default defineEventHandler(async (event) => {
  await requireAdmin(event)
  const id = Number(getRouterParam(event, 'id'))
  const body = await readBody<{ tier?: string, bracketOverride?: number | null, name?: string }>(event)
  const ts = nowIso()
  if (body.tier) {
    if (!['principal', 'secundario'].includes(body.tier)) throw createError({ statusCode: 400, statusMessage: 'Nivel inválido' })
    await run(event, 'UPDATE decks SET tier = ?, updated_at = ? WHERE id = ?', body.tier, ts, id)
  }
  if (body.bracketOverride !== undefined) {
    const b = body.bracketOverride
    if (b !== null && ![1, 2, 3, 4, 5].includes(b)) throw createError({ statusCode: 400, statusMessage: 'Bracket inválido' })
    await run(event, 'UPDATE decks SET bracket_override = ?, updated_at = ? WHERE id = ?', b, ts, id)
  }
  if (body.name?.trim()) await run(event, 'UPDATE decks SET name = ?, updated_at = ? WHERE id = ?', body.name.trim(), ts, id)
  return { ok: true }
})
