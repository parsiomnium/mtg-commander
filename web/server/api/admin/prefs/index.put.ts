// Marca o desmarca «no me gusta» en una carta. Al marcarla, sus sugerencias abiertas se descartan.
export default defineEventHandler(async (event) => {
  await requireAdmin(event)
  const body = await readBody<{ card: string, pref: 'no_me_gusta' | null, reason?: string }>(event)
  const card = String(body.card ?? '').trim()
  if (!card) throw createError({ statusCode: 400, statusMessage: 'Falta la carta' })
  const ts = nowIso()
  if (body.pref === 'no_me_gusta') {
    await run(event, `INSERT INTO card_prefs (card_name, pref, reason, created_at) VALUES (?, 'no_me_gusta', ?, ?)
      ON CONFLICT(card_name) DO UPDATE SET pref = excluded.pref, reason = excluded.reason`, card, body.reason?.trim() || null, ts)
    await run(event, `UPDATE suggestions SET status = 'descartada', status_reason = 'No me gusta', updated_at = ?
      WHERE card_name = ? AND status IN ('nueva', 'pospuesta')`, ts, card)
    return { ok: true }
  }
  await run(event, 'DELETE FROM card_prefs WHERE card_name = ?', card)
  // Vuelve a ofrecerse: las que se descartaron por esto se reabren.
  await run(event, `UPDATE suggestions SET status = 'nueva', status_reason = NULL, updated_at = ?
    WHERE card_name = ? AND status = 'descartada' AND status_reason = 'No me gusta'`, ts, card)
  return { ok: true }
})
