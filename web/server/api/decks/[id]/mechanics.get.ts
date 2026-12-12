// Cartas que existen para las mecánicas elegidas del mazo, cruzadas con la colección:
// en el mazo, en otro mazo, copia libre o por comprar (precio Scryfall en pesos).
export default defineEventHandler(async (event) => {
  const id = Number(getRouterParam(event, 'id'))
  const deck = await first<any>(event, 'SELECT id, user_id, color_identity, current_version_id FROM decks WHERE id = ?', id)
  if (!deck) throw createError({ statusCode: 404, statusMessage: 'Mazo no encontrado' })
  const fx = await latestFx(event)
  const ident = 'WUBRG'.split('').filter(c => (deck.color_identity ?? '').includes(c)).join('')
  const chosen = (await all<any>(event, 'SELECT mechanic FROM deck_mechanics WHERE deck_id = ?', id)).map(r => r.mechanic)
  const key = (n: string) => n.split(' // ')[0].toLowerCase()
  const deckRows = await all<any>(event, `SELECT dc.name, c.is_land FROM deck_cards dc LEFT JOIN cards c ON c.name = dc.name
    WHERE dc.version_id = ? AND dc.section = 'main' ORDER BY dc.name`, deck.current_version_id)
  const inDeck = new Set(deckRows.map(r => key(r.name)))
  const others = new Map<string, { id: number, name: string }[]>()
  for (const r of await all<any>(event, `SELECT d.id, d.name AS deck, dc.name FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id
      WHERE d.user_id = ? AND d.id != ?`, deck.user_id, id)) {
    const k = key(r.name)
    others.set(k, [...(others.get(k) ?? []), { id: r.id, name: r.deck.split(',')[0] }])
  }
  const free = new Map((await all<any>(event, 'SELECT card_name, free_qty FROM inventory WHERE user_id = ? AND free_qty > 0', deck.user_id)).map(r => [key(r.card_name), r.free_qty]))
  const wish = new Set((await all<any>(event, 'SELECT card_name FROM wishlist WHERE user_id = ?', deck.user_id)).map(r => key(r.card_name)))
  const out = []
  for (const m of chosen) {
    if (!MECHANICS[m]) continue
    const rows = await all<any>(event, 'SELECT * FROM mech_cards WHERE mechanic = ? AND identity = ? ORDER BY rank IS NULL, rank', m, ident)
    const cards = rows.map((r) => {
      const k = key(r.card_name)
      const where = inDeck.has(k) ? 'mazo' : free.has(k) ? 'libre' : others.has(k) ? 'otro' : 'comprar'
      return {
        name: r.card_name, oracleId: r.oracle_id, manaCost: r.mana_cost, type: r.type_line, text: r.oracle_text, rank: r.rank,
        usd: r.usd, clp: r.usd && fx ? Math.round(r.usd * fx.clp_per_usd) : null,
        where, decks: others.get(k) ?? [], free: free.get(k) ?? 0, wish: wish.has(k),
      }
    })
    out.push({
      key: m, label: MECHANICS[m].label, ready: rows.length > 0, fetchedAt: rows[0]?.fetched_at ?? null,
      counts: { mazo: cards.filter(c => c.where === 'mazo').length, libre: cards.filter(c => c.where === 'libre').length,
        otro: cards.filter(c => c.where === 'otro').length, comprar: cards.filter(c => c.where === 'comprar').length },
      cards,
    })
  }
  // Cartas del mazo que pueden salir para hacer espacio (no tierras)
  const deckCards = deckRows.filter(r => !r.is_land).map(r => r.name)
  return { deckCards, catalog: Object.entries(MECHANICS).map(([k, v]) => ({ key: k, label: v.label })), chosen, mechanics: out }
})
