// Aplica de una vez los puntos pendientes que no necesitan compra ni otro mazo (salen, y entran libres o básicas).
export default defineEventHandler(async (event) => {
  const me = await requireAdmin(event)
  const b = await readBody<{ reviewId: number }>(event)
  const r = await first<any>(event, 'SELECT id, deck_id FROM reviews WHERE id = ?', Number(b?.reviewId))
  if (!r) throw createError({ statusCode: 404, statusMessage: 'No existe esa revisión' })
  await requireDeckOwner(event, r.deck_id)
  const items = (await all<any>(event, "SELECT * FROM review_items WHERE review_id = ? AND status = 'pendiente' AND kind != 'nota' ORDER BY pos", r.id))
    .filter(i => !i.card_in || i.kind === 'sale' || !i.src || i.src === 'libre' || i.src === 'basica')
  if (!items.length) return { ok: true, applied: 0 }
  const add: string[] = [], remove: string[] = [], reasons: Record<string, string> = {}
  for (const i of items) {
    const why = String(i.short || i.reason || 'Revisión de Claude').slice(0, 120)
    if (i.card_in && i.kind !== 'sale') { add.push(i.card_in); reasons[i.card_in] = why }
    if (i.card_out && i.kind !== 'entra') { remove.push(i.card_out); reasons[i.card_out] = why }
  }
  await editDeckCards(event, me.id, r.deck_id, { add, remove }, `Revisión de Claude: ${items.length} cambios`, reasons)
  const now = nowIso()
  await run(event, `UPDATE review_items SET status = 'aplicada', answered_at = ? WHERE id IN (${items.map(() => '?').join(',')})`, now, ...items.map(i => i.id))
  await requestAnalysis(event)
  return { ok: true, applied: items.length, reminder: `${items.length} cambios aplicados. Haz lo mismo con las cartas físicas.` }
})
