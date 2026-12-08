// Cambia nivel de prioridad, bracket en que se juega, nombre, estrategias elegidas o nota de estrategia de un mazo.
export default defineEventHandler(async (event) => {
  const id = Number(getRouterParam(event, 'id'))
  await requireDeckOwner(event, id)
  const body = await readBody<{ tier?: string, bracketOverride?: number | null, name?: string, themes?: string[], strategyNote?: string }>(event)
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
  if (body.strategyNote !== undefined) {
    await run(event, 'UPDATE decks SET strategy_note = ?, updated_at = ? WHERE id = ?', body.strategyNote.trim().slice(0, 500) || null, ts, id)
  }
  if (Array.isArray(body.themes)) {
    const themes = [...new Set(body.themes.map(t => String(t).trim()).filter(t => /^[a-z0-9-]{1,60}$/.test(t)))].slice(0, 5)
    await run(event, 'DELETE FROM deck_themes WHERE deck_id = ?', id)
    for (const t of themes) await run(event, 'INSERT INTO deck_themes (deck_id, theme) VALUES (?, ?)', id, t)
  }
  if (body.name?.trim()) await run(event, 'UPDATE decks SET name = ?, updated_at = ? WHERE id = ?', body.name.trim(), ts, id)
  return { ok: true }
})
