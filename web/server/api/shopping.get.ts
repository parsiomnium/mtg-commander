// Lista de compras con precio Card Kingdom (impresión más barata) en pesos.
export default defineEventHandler(async (event) => {
  const fx = await latestFx(event)
  const items = await all<any>(event, `
    SELECT w.card_name, w.note, w.created_at, w.status, w.status_at, w.collected_at, w.deck_id, w.base_usd, d.name AS deck, p.usd, p.source,
      c.oracle_id, c.type_line, c.color_identity
    FROM wishlist w LEFT JOIN decks d ON d.id = w.deck_id LEFT JOIN prices p ON p.card_name = w.card_name LEFT JOIN cards c ON c.name = w.card_name
    WHERE w.user_id = 1 ORDER BY CASE w.status WHEN 'pendiente' THEN 0 WHEN 'comprada' THEN 1 WHEN 'en_camino' THEN 2 ELSE 3 END, p.usd DESC`)
  const building = await all<any>(event, `
    SELECT d.id, d.name, d.format, (SELECT COALESCE(SUM(quantity), 0) FROM deck_cards WHERE version_id = d.current_version_id) AS total
    FROM decks d`)
  const clp = (usd: number | null) => (usd && fx ? Math.round(usd * fx.clp_per_usd) : null)
  const list = items.map(i => ({
    name: i.card_name, oracleId: i.oracle_id ?? null, type: i.type_line ?? '', colors: i.color_identity ?? '', status: i.status ?? 'pendiente', statusAt: i.status_at, collectedAt: i.collected_at ?? null, deckId: i.deck_id, deck: i.deck, note: i.note, usd: i.usd, clp: clp(i.usd), source: i.source,
    baseClp: clp(i.base_usd),
    // Cambio desde que se agregó a la lista (negativo = bajó)
    change: i.base_usd && i.usd ? Math.round((i.usd / i.base_usd - 1) * 100) : null,
  }))
  return {
    fx,
    items: list,
    totalUsd: Math.round(list.reduce((a, i) => a + (i.usd ?? 0), 0) * 100) / 100,
    totalClp: list.reduce((a, i) => a + (i.clp ?? 0), 0),
    // Lo que falta comprar y lo ya comprado (comprada, en camino o llegó)
    pendingClp: list.filter(i => i.status === 'pendiente').reduce((a, i) => a + (i.clp ?? 0), 0),
    counts: Object.fromEntries(['pendiente', 'comprada', 'en_camino', 'llego'].map(k => [k, list.filter(i => i.status === k).length])),
    withoutPrice: list.filter(i => !i.usd).length,
    drops: list.filter(i => i.change != null && i.change <= -10),
    building: building.filter(b => b.total < (b.format === 'standard' ? 60 : 100)).map(b => ({ id: b.id, name: b.name, missing: (b.format === 'standard' ? 60 : 100) - b.total, size: b.format === 'standard' ? 60 : 100 })),
  }
})
