// Lista de compras con precio Card Kingdom (impresión más barata) en pesos.
export default defineEventHandler(async (event) => {
  const fx = await latestFx(event)
  const items = await all<any>(event, `
    SELECT w.card_name, w.note, w.created_at, w.deck_id, d.name AS deck, p.usd, p.source
    FROM wishlist w LEFT JOIN decks d ON d.id = w.deck_id LEFT JOIN prices p ON p.card_name = w.card_name
    ORDER BY p.usd DESC`)
  const building = await all<any>(event, `
    SELECT d.id, d.name, (SELECT COALESCE(SUM(quantity), 0) FROM deck_cards WHERE version_id = d.current_version_id) AS total
    FROM decks d`)
  const clp = (usd: number | null) => (usd && fx ? Math.round(usd * fx.clp_per_usd) : null)
  const list = items.map(i => ({ name: i.card_name, deckId: i.deck_id, deck: i.deck, note: i.note, usd: i.usd, clp: clp(i.usd), source: i.source }))
  return {
    fx,
    items: list,
    totalUsd: Math.round(list.reduce((a, i) => a + (i.usd ?? 0), 0) * 100) / 100,
    totalClp: list.reduce((a, i) => a + (i.clp ?? 0), 0),
    withoutPrice: list.filter(i => !i.usd).length,
    building: building.filter(b => b.total < 100).map(b => ({ id: b.id, name: b.name, missing: 100 - b.total })),
  }
})
