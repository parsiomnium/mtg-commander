// Cartas que no le gustan (no se sugieren en ningún mazo).
export default defineEventHandler(async (event) => {
  const rows = await all<any>(event, 'SELECT card_name, pref, reason, created_at FROM card_prefs ORDER BY created_at DESC')
  const info = await cardsByName(event, rows.map(r => r.card_name))
  return { prefs: rows.map(r => ({ ...r, oracleId: info.get(r.card_name)?.oracle_id ?? null })) }
})
