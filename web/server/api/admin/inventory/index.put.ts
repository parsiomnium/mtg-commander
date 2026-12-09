// Respuesta a "¿Tienes otra copia?": se guarda por carta y no se vuelve a preguntar.
export default defineEventHandler(async (event) => {
  const me = await requireAdmin(event)
  const body = await readBody<{ card: string, freeQty: number | null }>(event)
  if (!body?.card) throw createError({ statusCode: 400, statusMessage: 'Falta la carta' })
  const ts = nowIso()
  const before = (await first<{ free_qty: number }>(event, 'SELECT free_qty FROM inventory WHERE user_id = ? AND card_name = ? AND known = 1', me.id, body.card))?.free_qty ?? 0
  if (body.freeQty === null) {
    await run(event, 'DELETE FROM inventory WHERE user_id = ? AND card_name = ?', me.id, body.card) // vuelve a "no sé"
  } else {
    const qty = Math.max(0, Math.floor(Number(body.freeQty) || 0))
    await run(event, `INSERT INTO inventory (user_id, card_name, free_qty, known, source, updated_at) VALUES (?,?,?,1,'respuesta',?)
      ON CONFLICT(user_id, card_name) DO UPDATE SET free_qty = excluded.free_qty, known = 1, source = 'respuesta', updated_at = excluded.updated_at`,
    me.id, body.card, qty, ts)
  }
  const after = body.freeQty === null ? 0 : Math.max(0, Math.floor(Number(body.freeQty) || 0))
  if (after !== before) await run(event, "INSERT INTO collection_log (user_id, kind, card_name, delta, created_at) VALUES (?, 'manual', ?, ?, ?)", me.id, body.card, after - before, ts)
  // Refleja la respuesta en las sugerencias abiertas de esa carta sin esperar al job.
  const open = await all<any>(event, "SELECT id, detail FROM suggestions WHERE card_name = ? AND status IN ('nueva','pospuesta') AND deck_id IN (SELECT id FROM decks WHERE user_id = ?)", body.card, me.id)
  for (const s of open) {
    const d = parseJSON<any>(s.detail, {})
    d.source = body.freeQty === null ? { status: 'preguntar', free_qty: null }
      : body.freeQty > 0 ? { status: 'copia_libre', free_qty: body.freeQty } : { status: 'sin_copia', free_qty: 0 }
    await run(event, 'UPDATE suggestions SET detail = ? WHERE id = ?', JSON.stringify(d), s.id)
  }
  return { ok: true }
})
