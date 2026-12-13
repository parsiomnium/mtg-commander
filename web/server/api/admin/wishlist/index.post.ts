// Agrega o quita una carta de la lista de compras, cambia su estado o suma a la colección una que llegó.
// { card, deckId?, note?, remove?, status?, collect? }
export default defineEventHandler(async (event) => {
  const me = await requireAdmin(event)
  const body = await readBody<{ card: string, deckId?: number | null, note?: string, remove?: boolean, status?: string, collect?: boolean }>(event)
  if (!body?.card?.trim()) throw createError({ statusCode: 400, statusMessage: 'Falta la carta' })
  if (body.collect) {
    const w = await first<{ status: string, collected_at: string | null }>(event, 'SELECT status, collected_at FROM wishlist WHERE user_id = ? AND card_name = ?', me.id, body.card)
    if (!w) throw createError({ statusCode: 404, statusMessage: 'No está en la lista de compras' })
    if (w.status !== 'llego') throw createError({ statusCode: 409, statusMessage: 'Primero hay que marcarla como «Llegó»' })
    if (w.collected_at) throw createError({ statusCode: 409, statusMessage: 'Ya se sumó a la colección' })
    const ts = nowIso()
    await batch(event, [
      { sql: `INSERT INTO inventory (user_id, card_name, free_qty, known, source, updated_at) VALUES (?,?,1,1,'importacion',?)
        ON CONFLICT(user_id, card_name) DO UPDATE SET free_qty = inventory.free_qty + 1, known = 1, updated_at = excluded.updated_at`, params: [me.id, body.card, ts] },
      { sql: "INSERT INTO collection_log (user_id, kind, card_name, delta, note, created_at) VALUES (?, 'manual', ?, 1, 'Llegó de compras', ?)", params: [me.id, body.card, ts] },
      { sql: 'UPDATE wishlist SET collected_at = ? WHERE user_id = ? AND card_name = ?', params: [ts, me.id, body.card] },
    ])
    await requestAnalysis(event)
    return { ok: true }
  }
  if (body.status) {
    if (!['pendiente', 'comprada', 'en_camino', 'llego'].includes(body.status)) throw createError({ statusCode: 400, statusMessage: 'Estado no válido' })
    // Si vuelve a un estado anterior (otra copia en camino), el botón de colección aparece de nuevo al llegar.
    await run(event, `UPDATE wishlist SET status = ?, status_at = ?, collected_at = CASE WHEN ? = 'llego' THEN collected_at ELSE NULL END
      WHERE user_id = ? AND card_name = ?`, body.status, nowIso(), body.status, me.id, body.card)
    return { ok: true }
  }
  if (body.remove) {
    await run(event, 'DELETE FROM wishlist WHERE user_id = ? AND card_name = ?', me.id, body.card)
    return { ok: true }
  }
  if (body.deckId) await requireDeckOwner(event, Number(body.deckId))
  await ensureCards(event, [body.card.trim()])
  // base_usd: precio de hoy, para avisar si baja
  await run(event, `INSERT INTO wishlist (user_id, card_name, deck_id, note, created_at, base_usd)
    VALUES (?,?,?,?,?,(SELECT usd FROM prices WHERE card_name = ?))
    ON CONFLICT(user_id, card_name) DO UPDATE SET deck_id = excluded.deck_id, note = excluded.note`,
  me.id, body.card.trim(), body.deckId ?? null, body.note ?? null, nowIso(), body.card.trim())
  return { ok: true }
})
