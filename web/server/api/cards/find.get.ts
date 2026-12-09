// «¿Dónde está una carta?»: busca por nombre entre las copias libres y los mazos del perfil que se mira.
export default defineEventHandler(async (event) => {
  const q = String(getQuery(event).q ?? '').trim().slice(0, 60)
  if (q.length < 2) return { results: [] }
  const uid = (await viewUser(event)).id
  const like = `%${q}%`
  const rows = await all<any>(event, `WITH dk AS (SELECT dc.name, d.id, d.name AS deck FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id WHERE d.user_id = ?),
    n AS (SELECT card_name AS name FROM inventory WHERE user_id = ? AND free_qty > 0 AND card_name LIKE ? UNION SELECT name FROM dk WHERE name LIKE ?)
    SELECT n.name, c.oracle_id,
      (SELECT COALESCE(SUM(free_qty), 0) FROM inventory WHERE user_id = ? AND card_name = n.name) AS free,
      (SELECT GROUP_CONCAT(dk.id || '|' || dk.deck, ';;') FROM dk WHERE dk.name = n.name) AS decks
    FROM n LEFT JOIN cards c ON c.name = n.name ORDER BY n.name LIMIT 12`, uid, uid, like, like, uid)
  return {
    results: rows.map(r => ({
      name: r.name, oracleId: r.oracle_id ?? null, free: r.free,
      decks: (r.decks ? String(r.decks).split(';;') : []).map((x: string) => { const [id, ...n] = x.split('|'); return { id: Number(id), name: n.join('|') } }),
    })),
  }
})
