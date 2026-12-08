// Lista de compras con precio Card Kingdom (impresión más barata) en pesos.
export default defineEventHandler(async (event) => {
  const fx = await latestFx(event)
  const view = await viewUser(event)
  const items = await all<any>(event, `
    SELECT w.card_name, w.note, w.created_at, w.deck_id, w.base_usd, d.name AS deck, p.usd, p.source
    FROM wishlist w LEFT JOIN decks d ON d.id = w.deck_id LEFT JOIN prices p ON p.card_name = w.card_name
    WHERE w.user_id = ? ORDER BY p.usd DESC`, view.id)
  const building = await all<any>(event, `
    SELECT d.id, d.name, (SELECT COALESCE(SUM(quantity), 0) FROM deck_cards WHERE version_id = d.current_version_id) AS total
    FROM decks d WHERE d.user_id = ?`, view.id)
  const clp = (usd: number | null) => (usd && fx ? Math.round(usd * fx.clp_per_usd) : null)
  const list = items.map(i => ({
    name: i.card_name, deckId: i.deck_id, deck: i.deck, note: i.note, usd: i.usd, clp: clp(i.usd), source: i.source,
    baseClp: clp(i.base_usd),
    // Cambio desde que se agregó a la lista (negativo = bajó)
    change: i.base_usd && i.usd ? Math.round((i.usd / i.base_usd - 1) * 100) : null,
  }))
  return {
    fx,
    items: list,
    totalUsd: Math.round(list.reduce((a, i) => a + (i.usd ?? 0), 0) * 100) / 100,
    totalClp: list.reduce((a, i) => a + (i.clp ?? 0), 0),
    withoutPrice: list.filter(i => !i.usd).length,
    drops: list.filter(i => i.change != null && i.change <= -10),
    building: building.filter(b => b.total < 100).map(b => ({ id: b.id, name: b.name, missing: 100 - b.total })),
  }
})
