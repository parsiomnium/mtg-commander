// Buscador de mazos Commander oficiales (índice de MTGJSON que baja el job). ?q=nombre, código o comandante
export default defineEventHandler(async (event) => {
  const q = String(getQuery(event).q ?? '').trim()
  const rows = q.length >= 2
    ? await all<any>(event, `SELECT file_name, name, code, release_date, commanders FROM precon_index WHERE name LIKE ? OR code LIKE ? OR commanders LIKE ?
        ORDER BY release_date DESC LIMIT 25`, `%${q}%`, `%${q}%`, `%${q}%`)
    : await all<any>(event, 'SELECT file_name, name, code, release_date, commanders FROM precon_index ORDER BY release_date DESC LIMIT 25')
  const total = (await first<any>(event, 'SELECT COUNT(*) AS n FROM precon_index'))?.n ?? 0
  return { total, items: rows.map(r => ({ file: r.file_name, name: r.name, code: r.code, date: r.release_date, commanders: parseJSON<string[]>(r.commanders, []) })) }
})
