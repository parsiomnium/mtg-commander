// Vista previa de una lista pegada: qué entra, qué sale y qué cartas no se reconocen. No guarda nada del mazo.
export default defineEventHandler(async (event) => {
  const me = await requireAdmin(event)
  const body = await readBody<{ text: string, deckId?: number }>(event)
  if (body?.deckId) await requireDeckOwner(event, Number(body.deckId))
  const { parsed, renamed } = await parseAndResolve(event, body?.text ?? '')
  if (!parsed.commanders.length) {
    throw createError({ statusCode: 400, statusMessage: 'No encontré el comandante: debe ir al final, separado por una línea en blanco.' })
  }
  const notFound = await ensureCards(event, Object.keys(allCards(parsed)))
  const old = body.deckId ? await currentList(event, body.deckId) : {}
  const { added, removed } = diffCards(old, allCards(parsed))
  // Para cada carta que entra: ¿viene de otro mazo o de una copia libre?
  const names = Object.keys(added)
  // Se lee todo lo de la persona y se filtra aquí: evita superar los 100 parámetros de D1 con listas grandes
  const wanted = new Set(names)
  const where = names.length ? (await all<{ name: string, deck: string }>(event, `
    SELECT dc.name, d.name AS deck FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id
    WHERE d.user_id = ? AND d.id != ?`, me.id, body.deckId ?? 0)).filter(w => wanted.has(w.name)) : []
  const free = names.length ? (await all<{ card_name: string, free_qty: number }>(event,
    'SELECT card_name, free_qty FROM inventory WHERE user_id = ? AND known = 1 AND free_qty > 0', me.id)).filter(f => wanted.has(f.card_name)) : []
  return {
    commanders: parsed.commanders, total: parsed.total, ignored: parsed.ignored, unparsed: parsed.unparsed,
    notFound, renamed, added, removed, isNew: !body.deckId,
    origins: Object.fromEntries(names.map(n => [n, {
      decks: where.filter(w => w.name === n).map(w => w.deck),
      free: free.find(f => f.card_name === n)?.free_qty ?? 0,
    }])),
  }
})
