// Acciones sobre una sugerencia: aplicar (con el origen elegido), descartar, posponer o reabrir.
export default defineEventHandler(async (event) => {
  const me = await requireAdmin(event)
  const id = Number(getRouterParam(event, 'id'))
  const body = await readBody<{ action: string, reason?: string, via?: 'copia' | 'comprar' | 'mover', days?: number, out?: string }>(event)
  const s = await first<any>(event, 'SELECT * FROM suggestions WHERE id = ?', id)
  if (!s) throw createError({ statusCode: 404, statusMessage: 'Sugerencia no encontrada' })
  await requireDeckOwner(event, s.deck_id)
  const ts = nowIso()
  switch (body.action) {
    case 'aplicar': {
      const reason = body.via === 'copia' ? 'Con copia libre' : body.via === 'comprar' ? 'Comprar' : body.via === 'mover' ? 'Mover desde otro mazo' : null
      const out = body.out?.trim() || s.out_name || ''
      await run(event, "UPDATE suggestions SET status = 'aplicada', status_reason = ?, updated_at = ? WHERE id = ?", [reason, out && `sale ${out}`].filter(Boolean).join(' · '), ts, id)
      if (body.via === 'comprar') {
        await run(event, 'INSERT INTO wishlist (user_id, card_name, deck_id, note, created_at, base_usd) VALUES (?,?,?,?,?,(SELECT usd FROM prices WHERE card_name = ?)) ON CONFLICT(user_id, card_name) DO NOTHING',
          me.id, s.card_name, s.deck_id, 'Desde una sugerencia', ts, s.card_name)
      }
      return { ok: true, reminder: 'Pon la carta física en el mazo y actualiza la lista (Moxfield y aquí).' }
    }
    case 'descartar':
      await run(event, "UPDATE suggestions SET status = 'descartada', status_reason = ?, updated_at = ? WHERE id = ?", body.reason?.trim() || null, ts, id)
      return { ok: true }
    case 'posponer': {
      const days = Math.min(Math.max(body.days ?? 7, 1), 90)
      const until = new Date(Date.now() + days * 86400_000).toISOString().slice(0, 10)
      await run(event, "UPDATE suggestions SET status = 'pospuesta', snooze_until = ?, updated_at = ? WHERE id = ?", until, ts, id)
      return { ok: true, until }
    }
    case 'reabrir':
      await run(event, "UPDATE suggestions SET status = 'nueva', status_reason = NULL, snooze_until = NULL, updated_at = ? WHERE id = ?", ts, id)
      return { ok: true }
    default:
      throw createError({ statusCode: 400, statusMessage: 'Acción inválida' })
  }
})
