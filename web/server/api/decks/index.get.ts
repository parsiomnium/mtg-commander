// Lista de mazos con sus números de resumen.
export default defineEventHandler(async (event) => {
  const uid = (await viewUser(event)).id
  const decks = await all<any>(event, `
    SELECT d.id, d.slug, d.name, d.format, d.commanders, d.color_identity, d.tier, d.featured, d.priority, d.role, d.target_bracket, d.bracket_override, d.updated_at,
      (SELECT COALESCE(SUM(dc.quantity), 0) FROM deck_cards dc WHERE dc.version_id = d.current_version_id) AS total,
      (SELECT computed FROM bracket b WHERE b.deck_id = d.id) AS bracket,
      (SELECT criteria FROM bracket b WHERE b.deck_id = d.id) AS bracket_criteria,
      (SELECT COALESCE(SUM(p.usd * dc.quantity), 0) FROM deck_cards dc
         LEFT JOIN card_names cn ON cn.name = dc.name
         LEFT JOIN cards c ON c.oracle_id = COALESCE(dc.oracle_id, cn.oracle_id)
         JOIN prices p ON p.card_name = COALESCE(c.name, dc.name)
       WHERE dc.version_id = d.current_version_id) AS usd,
      (SELECT COUNT(*) FROM review_items i WHERE i.review_id = (SELECT MAX(r.id) FROM reviews r WHERE r.deck_id = d.id) AND i.status = 'pendiente' AND i.kind != 'nota') AS suggestions,
      (SELECT COALESCE(dc.oracle_id, c.oracle_id, cn.oracle_id) FROM deck_cards dc
         LEFT JOIN cards c ON c.name = dc.name LEFT JOIN card_names cn ON cn.name = dc.name
       WHERE dc.version_id = d.current_version_id AND dc.section = 'commander' LIMIT 1) AS commander_oid
    FROM decks d WHERE d.user_id = ? ORDER BY d.featured DESC, d.tier = 'principal' DESC, d.priority IS NULL, d.priority, d.name`, uid)
  const fx = await latestFx(event)
  // Valor de las copias libres (para el total de la colección en la barra de arriba)
  const free = await first<{ usd: number }>(event, `SELECT COALESCE(SUM(i.free_qty * p.usd), 0) AS usd FROM inventory i
    JOIN prices p ON p.card_name = i.card_name WHERE i.user_id = ? AND i.known = 1 AND i.free_qty > 0`, COL)
  // Valor de todas las cartas en mazos, de ambos perfiles: la colección es una sola
  const inAll = await first<{ usd: number }>(event, `SELECT COALESCE(SUM(p.usd * dc.quantity), 0) AS usd FROM decks d
    JOIN deck_cards dc ON dc.version_id = d.current_version_id
    LEFT JOIN card_names cn ON cn.name = dc.name
    LEFT JOIN cards c ON c.oracle_id = COALESCE(dc.oracle_id, cn.oracle_id)
    JOIN prices p ON p.card_name = COALESCE(c.name, dc.name)`)
  return {
    totalClp: fx ? Math.round(((free?.usd ?? 0) + (inAll?.usd ?? 0)) * fx.clp_per_usd) : null,
    fx, freeClp: fx ? Math.round((free?.usd ?? 0) * fx.clp_per_usd) : null,
    decks: decks.map(d => {
      const criteria = parseJSON<any>(d.bracket_criteria, null)
      const gc = criteria?.criteria?.find((c: any) => c.key === 'game_changers')?.count ?? null
      return {
        id: d.id, slug: d.slug, name: d.name, commanders: parseJSON<string[]>(d.commanders, []),
        identity: d.color_identity, tier: d.tier, featured: !!d.featured, priority: d.priority, role: d.role, targetBracket: d.target_bracket, total: d.total, format: d.format, size: d.format === 'standard' ? 60 : 100, building: d.total < (d.format === 'standard' ? 60 : 100),
        bracket: d.bracket ?? null, playsAs: d.bracket_override ?? null,
        gameChangers: gc, usd: Math.round(d.usd * 100) / 100,
        clp: fx ? Math.round(d.usd * fx.clp_per_usd) : null, suggestions: d.suggestions, updatedAt: d.updated_at,
        commanderOid: d.commander_oid ?? null,
      }
    }),
  }
})
