// Acciones sobre una sugerencia: aplicar (con el origen elegido), descartar, posponer o reabrir.
export default defineEventHandler(async (event) => {
  const me = await requireAdmin(event)
  const id = Number(getRouterParam(event, 'id'))
  const body = await readBody<{ action: string, reason?: string, via?: 'copia' | 'comprar' | 'mover', days?: number, out?: string, donorId?: number, outTo?: 'libre' | 'donante' }>(event)
  const s = await first<any>(event, 'SELECT * FROM suggestions WHERE id = ?', id)
  if (!s) throw createError({ statusCode: 404, statusMessage: 'Sugerencia no encontrada' })
  await requireDeckOwner(event, s.deck_id)
  const ts = nowIso()
  switch (body.action) {
    case 'aplicar': {
      const reason = body.via === 'copia' ? 'Con copia libre' : body.via === 'comprar' ? 'Comprar' : body.via === 'mover' ? 'Mover desde otro mazo' : null
      const out = body.out?.trim() || s.out_name || ''
      const deck = await first<{ name: string }>(event, 'SELECT name FROM decks WHERE id = ?', s.deck_id)
      const done: string[] = []
      // Cambia las listas de verdad: el mazo que entrega (si se mueve) y el mazo que recibe
      if (body.via === 'mover') {
        const donorId = Number(body.donorId)
        if (!donorId) throw createError({ statusCode: 400, statusMessage: 'Falta el mazo desde el que se mueve' })
        await requireDeckOwner(event, donorId)
        const donor = await first<{ name: string }>(event, 'SELECT name FROM decks WHERE id = ?', donorId)
        // Tierra que se mueve: el mazo que la cede recibe una básica (viene en la sugerencia)
        const basic = (parseJSON<any>(s.detail, {}).donors ?? []).find((d: any) => d.deck_id === donorId)?.basic_back as string | undefined
        const back = body.outTo === 'donante' && out ? out : basic
        await editDeckCards(event, me.id, donorId, { remove: [s.card_name], add: back ? [back] : [] },
          `Sugerencia: ${s.card_name} se va a ${deck?.name}${back ? `, entra ${back}` : ''}`,
          { [s.card_name]: `Movida a ${deck?.name}`, ...(back ? { [back]: basic === back ? 'Reemplaza la tierra cedida' : `Viene de ${deck?.name}` } : {}) })
        done.push(`${donor?.name}: sale ${s.card_name}${back ? `, entra ${back}` : ''}`)
      }
      if (body.via === 'copia' || body.via === 'mover') {
        const moved = body.via === 'mover' && body.outTo === 'donante'
        await editDeckCards(event, me.id, s.deck_id, { add: [s.card_name], remove: out ? [out] : [] },
          `Sugerencia: entra ${s.card_name}${out ? `, sale ${out}` : ''}`,
          { [s.card_name]: body.via === 'mover' ? 'Movida desde otro mazo (sugerencia)' : 'Copia libre (sugerencia)', ...(out ? { [out]: moved ? 'Se fue al otro mazo' : 'Queda como copia libre' } : {}) })
        done.push(`${deck?.name}: entra ${s.card_name}${out ? `, sale ${out}` : ''}`)
      }
      await run(event, "UPDATE suggestions SET status = 'aplicada', status_reason = ?, updated_at = ? WHERE id = ?", [reason, out && `sale ${out}`].filter(Boolean).join(' · '), ts, id)
      if (body.via === 'comprar') {
        await run(event, 'INSERT INTO wishlist (user_id, card_name, deck_id, note, created_at, base_usd) VALUES (?,?,?,?,?,(SELECT usd FROM prices WHERE card_name = ?)) ON CONFLICT(user_id, card_name) DO NOTHING',
          me.id, s.card_name, s.deck_id, 'Desde una sugerencia', ts, s.card_name)
      }
      return { ok: true, done, reminder: body.via === 'comprar' ? 'Quedó en la lista de compras. Cuando esté en la colección, agregarla al mazo.' : 'Listas actualizadas aquí. Hacer el mismo cambio en Moxfield y con las cartas físicas.' }
    }
    case 'no_mejora': {
      // Mejora directa rechazada: ese par no vuelve y los pares del mismo tipo bajan de puntaje
      const detail = parseJSON<any>(s.detail, {})
      await run(event, `INSERT INTO direct_rejects (user_id, card_name, out_name, category, created_at) VALUES (?,?,?,?,?)
        ON CONFLICT(user_id, card_name, out_name) DO NOTHING`, me.id, s.card_name, s.out_name ?? '', detail.direct_category ?? null, ts)
      await run(event, "UPDATE suggestions SET status = 'descartada', status_reason = 'No es mejora', updated_at = ? WHERE id = ?", ts, id)
      return { ok: true }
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
