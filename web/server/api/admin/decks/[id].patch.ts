// Cambia nivel de prioridad, destacado en Inicio, precon, bracket en que se juega, nombre, estrategias elegidas o nota de estrategia de un mazo.
export default defineEventHandler(async (event) => {
  const id = Number(getRouterParam(event, 'id'))
  await requireDeckOwner(event, id)
  const body = await readBody<{ plan?: any, role?: string, targetBracket?: number | null, maxUsd?: number | null, mechanics?: string[], tier?: string, featured?: boolean, precon?: string | null, bracketOverride?: number | null, name?: string, themes?: string[], strategyNote?: string }>(event)
  const ts = nowIso()
  if (body.tier) {
    if (!['principal', 'secundario'].includes(body.tier)) throw createError({ statusCode: 400, statusMessage: 'Nivel inválido' })
    await run(event, 'UPDATE decks SET tier = ?, updated_at = ? WHERE id = ?', body.tier, ts, id)
  }
  if (body.role) {
    // Rol del mazo: prioridad pesa como Principal; el resto como Secundario
    if (!['prioridad', 'proyecto', 'donante', 'intocable'].includes(body.role)) throw createError({ statusCode: 400, statusMessage: 'Rol inválido' })
    await run(event, 'UPDATE decks SET role = ?, tier = ?, updated_at = ? WHERE id = ?', body.role, body.role === 'prioridad' ? 'principal' : 'secundario', ts, id)
    await requestAnalysis(event)
  }
  if (body.targetBracket !== undefined) {
    const b = body.targetBracket ? Math.max(1, Math.min(5, Math.round(Number(body.targetBracket)))) : null
    await run(event, 'UPDATE decks SET target_bracket = ?, updated_at = ? WHERE id = ?', b, ts, id)
    await requestAnalysis(event)
  }
  if (body.maxUsd !== undefined) {
    const m = body.maxUsd && Number(body.maxUsd) > 0 ? Math.round(Number(body.maxUsd) * 100) / 100 : null
    await run(event, 'UPDATE decks SET max_card_usd = ?, updated_at = ? WHERE id = ?', m, ts, id)
    await requestAnalysis(event)
  }
  if (body.featured !== undefined) await run(event, 'UPDATE decks SET featured = ?, updated_at = ? WHERE id = ?', body.featured ? 1 : 0, ts, id)
  if (body.precon !== undefined) {
    const p = body.precon ? String(body.precon).trim() : null
    if (p && !(await first(event, 'SELECT 1 FROM precon_index WHERE file_name = ?', p))) throw createError({ statusCode: 400, statusMessage: 'Precon desconocido' })
    await run(event, 'UPDATE decks SET precon = ?, updated_at = ? WHERE id = ?', p, ts, id)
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
  if (Array.isArray(body.mechanics)) {
    const ms = [...new Set(body.mechanics.map(String))].filter(m => MECHANICS[m]).slice(0, 4)
    await run(event, 'DELETE FROM deck_mechanics WHERE deck_id = ?', id)
    for (const m of ms) await run(event, 'INSERT INTO deck_mechanics (deck_id, mechanic) VALUES (?, ?)', id, m)
    await requestAnalysis(event)
  }
  if (body.plan !== undefined) {
    // Plan del mazo: null = volver a la propuesta automática
    const p = body.plan === null ? null : cleanPlan(body.plan)
    await run(event, 'UPDATE decks SET plan = ?, updated_at = ? WHERE id = ?', p ? JSON.stringify(p) : null, ts, id)
    await requestAnalysis(event)
  }
  if (body.name?.trim()) await run(event, 'UPDATE decks SET name = ?, updated_at = ? WHERE id = ?', body.name.trim(), ts, id)
  return { ok: true }
})
