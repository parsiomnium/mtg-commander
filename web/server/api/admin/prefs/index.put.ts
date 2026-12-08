// Marca o desmarca «no me gusta» en una carta. Al marcarla, sus sugerencias abiertas se descartan.
export default defineEventHandler(async (event) => {
  const me = await requireAdmin(event)
  const body = await readBody<{ card: string, pref: 'no_me_gusta' | null, reason?: string }>(event)
  const card = String(body.card ?? '').trim()
  if (!card) throw createError({ statusCode: 400, statusMessage: 'Falta la carta' })
  const ts = nowIso()
  if (body.pref === 'no_me_gusta') {
    await run(event, `INSERT INTO card_prefs (user_id, card_name, pref, reason, created_at) VALUES (?, ?, 'no_me_gusta', ?, ?)
      ON CONFLICT(user_id, card_name) DO UPDATE SET pref = excluded.pref, reason = excluded.reason`, me.id, card, body.reason?.trim() || null, ts)
    await run(event, `UPDATE suggestions SET status = 'descartada', status_reason = 'No me gusta', updated_at = ?
      WHERE card_name = ? AND status IN ('nueva', 'pospuesta') AND deck_id IN (SELECT id FROM decks WHERE user_id = ?)`, ts, card, me.id)
    return { ok: true }
  }
  await run(event, 'DELETE FROM card_prefs WHERE user_id = ? AND card_name = ?', me.id, card)
  // Vuelve a ofrecerse: las que se descartaron por esto se reabren.
  await run(event, `UPDATE suggestions SET status = 'nueva', status_reason = NULL, updated_at = ?
    WHERE card_name = ? AND status = 'descartada' AND status_reason = 'No me gusta' AND deck_id IN (SELECT id FROM decks WHERE user_id = ?)`, ts, card, me.id)
  return { ok: true }
})
