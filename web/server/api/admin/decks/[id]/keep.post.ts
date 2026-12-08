// «La elegí a propósito»: { card, keep, reason? }. La carta deja de proponerse para salir (sugerencias y recortes).
export default defineEventHandler(async (event) => {
  const deckId = Number(getRouterParam(event, 'id'))
  await requireDeckOwner(event, deckId)
  const b = await readBody<{ card: string, keep: boolean, reason?: string }>(event)
  const card = String(b?.card ?? '').trim()
  if (!card) throw createError({ statusCode: 400, statusMessage: 'Falta la carta' })
  if (b.keep) {
    const reason = b.reason?.trim() || null
    await run(event, `INSERT INTO deck_keeps (deck_id, card_name, reason, created_at) VALUES (?,?,?,?)
      ON CONFLICT(deck_id, card_name) DO UPDATE SET reason = excluded.reason`, deckId, card, reason, nowIso())
    if (reason) await run(event, 'INSERT INTO journal (deck_id, body, cards, created_at) VALUES (?,?,?,?)',
      deckId, `La elegí a propósito: ${card}. ${reason}`, JSON.stringify([card]), nowIso())
  } else {
    await run(event, 'DELETE FROM deck_keeps WHERE deck_id = ? AND card_name = ?', deckId, card)
  }
  return { ok: true }
})
