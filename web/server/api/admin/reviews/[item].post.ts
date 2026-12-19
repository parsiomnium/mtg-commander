// Respuesta a un punto de la revisión de Claude: aplicar, no (con motivo), comentar o mandar a Compras.
export default defineEventHandler(async (event) => {
  const me = await requireAdmin(event)
  const itemId = Number(getRouterParam(event, 'item'))
  const b = await readBody<{ action: 'aplicar' | 'no' | 'comentar' | 'deshacer', text?: string }>(event)
  const it = await first<any>(event, 'SELECT i.*, r.deck_id FROM review_items i JOIN reviews r ON r.id = i.review_id WHERE i.id = ?', itemId)
  if (!it) throw createError({ statusCode: 404, statusMessage: 'No existe ese punto' })
  await requireDeckOwner(event, it.deck_id)
  const text = b?.text ? String(b.text).trim().slice(0, 500) : null
  const now = nowIso()
  if (b.action === 'comentar') {
    await run(event, 'UPDATE review_items SET answer = ?, answered_at = ? WHERE id = ?', text, now, itemId)
    return { ok: true }
  }
  if (b.action === 'no') {
    await run(event, "UPDATE review_items SET status = 'rechazada', answer = COALESCE(?, answer), answered_at = ? WHERE id = ?", text, now, itemId)
    return { ok: true }
  }
  if (b.action === 'deshacer') {
    if (it.status === 'pendiente') throw createError({ statusCode: 400, statusMessage: 'No hay nada que deshacer' })
    let reminder: string | undefined
    if (it.status === 'aplicada') {
      // Vuelve la lista a como estaba: entra lo que salió y sale lo que entró (queda como copia libre)
      const back = it.card_out && it.kind !== 'entra' ? it.card_out as string : null
      const gone = it.card_in && it.kind !== 'sale' ? it.card_in as string : null
      const deck = await first<any>(event, 'SELECT name FROM decks WHERE id = ?', it.deck_id)
      await editDeckCards(event, me.id, it.deck_id, { add: back ? [back] : [], remove: gone ? [gone] : [] },
        `Deshecho: ${[back && `vuelve ${back}`, gone && `sale ${gone}`].filter(Boolean).join(', ')}`,
        { ...(back ? { [back]: 'Se deshizo el cambio de la revisión' } : {}), ...(gone ? { [gone]: 'Se deshizo el cambio de la revisión' } : {}) })
      await requestAnalysis(event)
      reminder = `${deck?.name}: ${[back && `volvió ${back}`, gone && `salió ${gone} (queda libre)`].filter(Boolean).join(', ')}. Haz lo mismo con las cartas físicas.`
    }
    if (it.status === 'en_compras' && it.card_in) {
      await run(event, "DELETE FROM wishlist WHERE user_id = ? AND card_name = ? AND status = 'pendiente'", COL, it.card_in)
      reminder = `${it.card_in} salió de Compras.`
    }
    await run(event, "UPDATE review_items SET status = 'pendiente', answered_at = ? WHERE id = ?", now, itemId)
    return { ok: true, reminder, changed: it.status === 'aplicada' }
  }
  if (b.action !== 'aplicar' || it.status !== 'pendiente') throw createError({ statusCode: 400, statusMessage: 'Ese punto ya está respondido' })
  const deck = await first<any>(event, 'SELECT name FROM decks WHERE id = ?', it.deck_id)
  const add = it.card_in && it.kind !== 'sale' ? it.card_in as string : null
  const out = it.card_out && it.kind !== 'entra' ? it.card_out as string : null
  if (add && it.src === 'compra') {
    await run(event, 'INSERT INTO wishlist (user_id, card_name, deck_id, note, created_at, base_usd) VALUES (?,?,?,?,?,(SELECT usd FROM prices WHERE card_name = ?)) ON CONFLICT(user_id, card_name) DO NOTHING',
      COL, add, it.deck_id, `Revisión de Claude${out ? ` · por ${out}` : ''}`, now, add)
    await run(event, "UPDATE review_items SET status = 'en_compras', answered_at = ? WHERE id = ?", now, itemId)
    return { ok: true, reminder: `${add} quedó en Compras. Cuando llegue, se hace el cambio${out ? ` por ${out}` : ''}.` }
  }
  const from = typeof it.src === 'string' && it.src.startsWith('mazo:') ? Number(it.src.slice(5)) : null
  if (add && from) {
    await requireDeckOwner(event, from)
    await editDeckCards(event, me.id, from, { remove: [add] }, `Se movió ${add} a ${deck?.name}`, { [add]: `Movida a ${deck?.name} (revisión de Claude)` })
  }
  const reason = (it.reason as string || '').slice(0, 120)
  await editDeckCards(event, me.id, it.deck_id, { add: add ? [add] : [], remove: out ? [out] : [] },
    `Revisión de Claude: ${[add && `entra ${add}`, out && `sale ${out}`].filter(Boolean).join(', ')}`,
    { ...(add ? { [add]: reason || 'Revisión de Claude' } : {}), ...(out ? { [out]: reason || 'Revisión de Claude' } : {}) })
  await run(event, "UPDATE review_items SET status = 'aplicada', answered_at = ? WHERE id = ?", now, itemId)
  await requestAnalysis(event)
  return { ok: true, reminder: 'Lista actualizada. Haz el mismo cambio con las cartas físicas.' }
})
