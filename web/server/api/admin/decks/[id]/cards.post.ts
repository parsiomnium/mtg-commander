// Agregar o sacar una carta desde la web (pestaña Cartas). Guarda una versión nueva igual que «Actualizar lista».
export default defineEventHandler(async (event) => {
  const deckId = Number(getRouterParam(event, 'id'))
  const me = await requireDeckOwner(event, deckId)
  const body = await readBody<{ add?: string, remove?: string, reason?: string }>(event)
  const rows = await all<{ name: string, quantity: number, section: string }>(event,
    'SELECT dc.name, dc.quantity, dc.section FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id WHERE d.id = ?', deckId)
  const main = new Map<string, number>()
  const commanders: string[] = []
  for (const r of rows) {
    if (r.section === 'commander') commanders.push(r.name)
    else main.set(r.name, (main.get(r.name) ?? 0) + r.quantity)
  }
  let changed = ''
  if (body?.remove) {
    const n = body.remove
    if (!main.has(n)) throw createError({ statusCode: 400, statusMessage: commanders.includes(n) ? 'El comandante no se saca desde aquí' : 'Esa carta no está en el mazo' })
    const q = main.get(n)! - 1
    if (q > 0) main.set(n, q); else main.delete(n)
    changed = `sale ${n}`
  }
  if (body?.add) {
    const n = body.add.trim()
    takePendingNames()
    const notFound = await ensureCards(event, [n])
    const busy = takePendingNames()
    if (notFound.length && !busy.length) throw createError({ statusCode: 400, statusMessage: `Scryfall no reconoce «${n}»` })
    const real = (await first<{ name: string }>(event,
      'SELECT c.name FROM cards c WHERE c.name = ? UNION ALL SELECT c.name FROM card_names cn JOIN cards c ON c.oracle_id = cn.oracle_id WHERE cn.name = ? LIMIT 1', n, n))?.name ?? n
    if (main.has(real) && !BASIC_LANDS.has(real)) throw createError({ statusCode: 400, statusMessage: `${real} ya está en el mazo` })
    main.set(real, (main.get(real) ?? 0) + 1)
    changed = `entra ${real}`
  }
  if (!changed) throw createError({ statusCode: 400, statusMessage: 'Nada que cambiar' })
  const text = [...main].map(([n, q]) => `${q} ${n}`).join('\n') + '\n\n' + commanders.map(c => `1 ${c}`).join('\n')
  const reasons = body.reason?.trim() ? { [body.add?.trim() || body.remove!]: body.reason.trim() } : undefined
  const r = await saveDeckVersion(event, { userId: me.id, deckId, text, reasons, note: `Desde la web: ${changed}` })
  return { ...r, pendingData: takePendingNames().length > 0 }
})
