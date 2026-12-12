// Nombres de las cartas del mazo (sin tierras), para elegir cuál sale al traer otra.
export default defineEventHandler(async (event) => {
  const id = Number(getRouterParam(event, 'id'))
  const rows = await all<any>(event, `SELECT dc.name FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id
    LEFT JOIN cards c ON c.name = dc.name WHERE d.id = ? AND dc.section = 'main' AND COALESCE(c.is_land, 0) = 0 ORDER BY dc.name`, id)
  return { names: rows.map(r => r.name) }
})
