// Agregar o sacar una carta desde la web (pestaña Cartas). Guarda una versión nueva igual que «Actualizar lista».
export default defineEventHandler(async (event) => {
  const deckId = Number(getRouterParam(event, 'id'))
  const me = await requireDeckOwner(event, deckId)
  const body = await readBody<{ add?: string, remove?: string, reason?: string }>(event)
  let changed = ''
  const add: string[] = [], remove: string[] = []
  if (body?.remove) {
    const n = body.remove
    remove.push(n)
    changed = `sale ${n}`
  }
  if (body?.add) {
    let n = body.add.trim()
    takePendingNames()
    let notFound = await ensureCards(event, [n])
    if (notFound.length) {
      // Nombre aproximado: buscar en la colección y en Scryfall
      const guess = await fuzzyName(event, n, me.id)
      if (guess) { n = guess; notFound = await ensureCards(event, [n]) }
    }
    const busy = takePendingNames()
    if (notFound.length && !busy.length) throw createError({ statusCode: 400, statusMessage: `Scryfall no reconoce «${n}»` })
    const real = (await first<{ name: string }>(event,
      'SELECT c.name FROM cards c WHERE c.name = ? UNION ALL SELECT c.name FROM card_names cn JOIN cards c ON c.oracle_id = cn.oracle_id WHERE cn.name = ? LIMIT 1', n, n))?.name ?? n
    add.push(real)
    changed = `entra ${real}`
  }
  if (!changed) throw createError({ statusCode: 400, statusMessage: 'Nada que cambiar' })
  const reasons = body.reason?.trim() ? { [body.add?.trim() || body.remove!]: body.reason.trim() } : undefined
  const r = await editDeckCards(event, me.id, deckId, { add, remove }, `Desde la web: ${changed}`, reasons)
  return { ...r, pendingData: takePendingNames().length > 0 }
})
