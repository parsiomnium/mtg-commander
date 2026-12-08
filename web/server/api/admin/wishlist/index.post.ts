// Agrega o quita una carta de la lista de compras. { card, deckId?, note?, remove? }
export default defineEventHandler(async (event) => {
  const me = await requireAdmin(event)
  const body = await readBody<{ card: string, deckId?: number | null, note?: string, remove?: boolean }>(event)
  if (!body?.card?.trim()) throw createError({ statusCode: 400, statusMessage: 'Falta la carta' })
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
