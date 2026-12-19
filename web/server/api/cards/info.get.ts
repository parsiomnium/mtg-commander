// Ficha de una carta por nombre (para el modal): texto, tipo, funciones, precio y dónde está en el perfil que se mira.
export default defineEventHandler(async (event) => {
  const name = String(getQuery(event).name ?? '').trim().slice(0, 200)
  if (!name) throw createError({ statusCode: 400, statusMessage: 'Falta el nombre' })
  const uid = (await viewUser(event)).id
  const fx = await latestFx(event)
  const c = await first<any>(event, `SELECT c.oracle_id, c.name, c.mana_cost, c.type_line, c.oracle_text, c.game_changer, c.color_identity, c.is_land,
      COALESCE(c.roles_override, c.roles) AS roles, p.usd
    FROM cards c LEFT JOIN prices p ON p.card_name = c.name
    WHERE c.name = ? OR c.oracle_id = (SELECT oracle_id FROM card_names WHERE name = ?) LIMIT 1`, name, name)
  const cname = c?.name ?? name
  const free = await first<{ q: number }>(event, 'SELECT COALESCE(SUM(free_qty), 0) AS q FROM inventory WHERE user_id = ? AND card_name IN (?, ?)', uid, cname, name)
  const decks = await all<any>(event, `SELECT d.id, d.name, SUM(dc.quantity) AS q FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id
    WHERE d.user_id = ? AND dc.name IN (?, ?) GROUP BY d.id ORDER BY d.name`, uid, cname, name)
  const wish = await first<{ status: string }>(event, 'SELECT status FROM wishlist WHERE user_id = ? AND card_name IN (?, ?) LIMIT 1', uid, cname, name)
  return {
    wishlist: wish?.status ?? null,
    name: cname, oracleId: c?.oracle_id ?? null, manaCost: c?.mana_cost ?? null, type: c?.type_line ?? null, text: c?.oracle_text ?? null,
    gameChanger: !!c?.game_changer, identity: c?.color_identity ?? '', isLand: !!c?.is_land, roles: parseJSON<string[]>(c?.roles, []),
    clp: c?.usd != null && fx ? Math.round(c.usd * fx.clp_per_usd) : null,
    free: free?.q ?? 0, decks: decks.map(d => ({ id: d.id, name: d.name, quantity: d.q })),
  }
})
