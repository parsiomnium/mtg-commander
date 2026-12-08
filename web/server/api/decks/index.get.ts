// Lista de mazos con sus números de resumen.
export default defineEventHandler(async (event) => {
  const decks = await all<any>(event, `
    SELECT d.id, d.slug, d.name, d.commanders, d.color_identity, d.tier, d.bracket_override, d.updated_at,
      (SELECT COALESCE(SUM(dc.quantity), 0) FROM deck_cards dc WHERE dc.version_id = d.current_version_id) AS total,
      (SELECT computed FROM bracket b WHERE b.deck_id = d.id) AS bracket,
      (SELECT criteria FROM bracket b WHERE b.deck_id = d.id) AS bracket_criteria,
      (SELECT COALESCE(SUM(p.usd * dc.quantity), 0) FROM deck_cards dc
         LEFT JOIN card_names cn ON cn.name = dc.name
         LEFT JOIN cards c ON c.oracle_id = COALESCE(dc.oracle_id, cn.oracle_id)
         JOIN prices p ON p.card_name = COALESCE(c.name, dc.name)
       WHERE dc.version_id = d.current_version_id) AS usd,
      (SELECT COUNT(*) FROM suggestions s WHERE s.deck_id = d.id AND s.status = 'nueva') AS suggestions,
      (SELECT COALESCE(dc.oracle_id, c.oracle_id, cn.oracle_id) FROM deck_cards dc
         LEFT JOIN cards c ON c.name = dc.name LEFT JOIN card_names cn ON cn.name = dc.name
       WHERE dc.version_id = d.current_version_id AND dc.section = 'commander' LIMIT 1) AS commander_oid
    FROM decks d WHERE d.user_id = ? ORDER BY d.tier = 'principal' DESC, d.name`, (await viewUser(event)).id)
  const fx = await latestFx(event)
  return {
    fx,
    decks: decks.map(d => {
      const criteria = parseJSON<any>(d.bracket_criteria, null)
      const gc = criteria?.criteria?.find((c: any) => c.key === 'game_changers')?.count ?? null
      return {
        id: d.id, slug: d.slug, name: d.name, commanders: parseJSON<string[]>(d.commanders, []),
        identity: d.color_identity, tier: d.tier, total: d.total, building: d.total < 100,
        bracket: d.bracket ?? null, playsAs: d.bracket_override ?? null,
        gameChangers: gc, usd: Math.round(d.usd * 100) / 100,
        clp: fx ? Math.round(d.usd * fx.clp_per_usd) : null, suggestions: d.suggestions, updatedAt: d.updated_at,
        commanderOid: d.commander_oid ?? null,
      }
    }),
  }
})
