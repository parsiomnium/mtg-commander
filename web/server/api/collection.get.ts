// Colección: dónde está cada carta, copias repetidas entre mazos e inventario de copias libres.
export default defineEventHandler(async (event) => {
  const q = String(getQuery(event).q ?? '').trim()
  const view = await viewUser(event)
  const rows = await all<{ name: string, quantity: number, deck_id: number, deck: string }>(event, `
    SELECT dc.name, dc.quantity, d.id AS deck_id, d.name AS deck
    FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id
    WHERE d.user_id = ? ORDER BY dc.name`, view.id)
  const inventory = await all<any>(event, 'SELECT * FROM inventory WHERE user_id = ? ORDER BY card_name', view.id)
  const byCard = new Map<string, { name: string, decks: { id: number, name: string, quantity: number }[], free: number | null }>()
  for (const r of rows) {
    if (BASIC_LANDS.has(r.name)) continue
    const e = byCard.get(r.name) ?? { name: r.name, decks: [], free: null }
    e.decks.push({ id: r.deck_id, name: r.deck, quantity: r.quantity })
    byCard.set(r.name, e)
  }
  for (const i of inventory) {
    const e = byCard.get(i.card_name) ?? { name: i.card_name, decks: [], free: null }
    e.free = i.known ? i.free_qty : null
    byCard.set(i.card_name, e)
  }
  const all_ = [...byCard.values()]
  const needle = q.toLowerCase()
  return {
    results: q ? all_.filter(c => c.name.toLowerCase().includes(needle)).slice(0, 50) : [],
    repeated: all_.filter(c => c.decks.length > 1).sort((a, b) => b.decks.length - a.decks.length || a.name.localeCompare(b.name)),
    inventory: inventory.map(i => ({ name: i.card_name, free: i.free_qty, known: !!i.known, source: i.source, updatedAt: i.updated_at })),
  }
})
