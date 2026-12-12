// «¿Dónde está una carta?»: busca por nombre entre las copias libres y los mazos del perfil que se mira.
export default defineEventHandler(async (event) => {
  const q = String(getQuery(event).q ?? '').trim().slice(0, 60)
  if (q.length < 2) return { results: [] }
  const uid = (await viewUser(event)).id
  const like = `%${q}%`
  // Nombres en otro idioma (español): los alias guardados y, si no hay nada, Scryfall con nombres impresos
  const alias = (await all<any>(event, `SELECT c.name, cn.name AS printed FROM card_names cn JOIN cards c ON c.oracle_id = cn.oracle_id
    WHERE cn.name LIKE ? AND cn.name != c.name LIMIT 20`, like))
  const printed = new Map<string, string>(alias.map(a => [a.name, a.printed]))
  const engHits = (await first<any>(event, `SELECT COUNT(*) AS n FROM cards WHERE name LIKE ?`, like))?.n ?? 0
  if (!printed.size && !engHits && q.length >= 4) {
    try {
      const res: any = await $fetch('https://api.scryfall.com/cards/search', {
        query: { q: `"${q}" lang:es`, include_multilingual: 'true', unique: 'cards' },
        headers: { 'User-Agent': 'mtg-commander-analyzer/1.0 (+https://github.com/parsiomnium/mtg-commander)', Accept: 'application/json' },
      })
      for (const c of (res?.data ?? []).slice(0, 10)) printed.set(c.name, c.printed_name ?? c.card_faces?.[0]?.printed_name ?? q)
    } catch { /* sin resultados */ }
  }
  const extra = [...printed.keys()]
  const ph = extra.map(() => '?').join(',') || "''"
  const rows = await all<any>(event, `WITH dk AS (SELECT dc.name, d.id, d.name AS deck FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id WHERE d.user_id = ?),
    n AS (SELECT card_name AS name FROM inventory WHERE user_id = ? AND free_qty > 0 AND (card_name LIKE ? OR card_name IN (${ph}))
      UNION SELECT name FROM dk WHERE name LIKE ? OR name IN (${ph}))
    SELECT n.name, c.oracle_id,
      (SELECT COALESCE(SUM(free_qty), 0) FROM inventory WHERE user_id = ? AND card_name = n.name) AS free,
      (SELECT GROUP_CONCAT(dk.id || '|' || dk.deck, ';;') FROM dk WHERE dk.name = n.name) AS decks
    FROM n LEFT JOIN cards c ON c.name = n.name ORDER BY n.name LIMIT 12`, uid, uid, like, ...extra, like, ...extra, uid)
  // Cartas en español que no están en la colección: igual se ofrecen (para agregar o buscar)
  const seen = new Set(rows.map(r => r.name))
  const other = extra.filter(n => !seen.has(n)).slice(0, 6).map(n => ({ name: n, printed: printed.get(n), oracleId: null, free: 0, decks: [], owned: false }))
  return {
    other,
    results: rows.map(r => ({
      name: r.name, printed: printed.get(r.name) ?? null, oracleId: r.oracle_id ?? null, free: r.free,
      decks: (r.decks ? String(r.decks).split(';;') : []).map((x: string) => { const [id, ...n] = x.split('|'); return { id: Number(id), name: n.join('|') } }),
    })),
  }
})
