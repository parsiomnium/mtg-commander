// Novedades para Inicio y Compras: cartas nuevas para tus comandantes (lista «New Cards» de EDHREC, también de tus
// estrategias elegidas) que no tienes en ese mazo, y cartas de tu lista de compras que bajaron 10 % o más.
export default defineEventHandler(async (event) => {
  const fx = await latestFx(event)
  const clp = (usd: number | null) => (usd && fx ? Math.round(usd * fx.clp_per_usd) : null)
  const view = await viewUser(event)
  const decks = await all<any>(event, 'SELECT id, name, commanders, color_identity, current_version_id FROM decks WHERE user_id = ?', view.id)
  const prefs = new Set((await all<any>(event, 'SELECT card_name FROM card_prefs WHERE user_id = ?', view.id)).map(r => r.card_name))
  const general = await all<any>(event, `SELECT e.slug, e.card_name, e.inclusion, NULL AS theme, c.oracle_id, c.color_identity, p.usd
    FROM edhrec_cards e JOIN cards c ON c.name = e.card_name LEFT JOIN prices p ON p.card_name = e.card_name WHERE e.is_new = 1`)
  const themed = await all<any>(event, `SELECT tc.slug, tc.card_name, tc.inclusion, t.name AS theme, dt.deck_id, c.oracle_id, c.color_identity, p.usd
    FROM edhrec_theme_cards tc JOIN deck_themes dt ON dt.theme = tc.theme
    JOIN edhrec_themes t ON t.slug = tc.slug AND t.theme = tc.theme
    JOIN cards c ON c.name = tc.card_name LEFT JOIN prices p ON p.card_name = tc.card_name WHERE tc.is_new = 1`)
  const owned = await all<any>(event, 'SELECT d.id, dc.name FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id WHERE d.user_id = ?', view.id)
  const inDeck = new Set(owned.map(o => `${o.id}|${o.name}`))
  const out: any[] = []
  for (const d of decks) {
    const cmd = parseJSON<string[]>(d.commanders, [])
    if (!cmd[0]) continue
    const slug = slugify(cmd[0])
    const rows = [...general.filter(g => g.slug === slug), ...themed.filter(t => t.slug === slug && t.deck_id === d.id)]
    const seen = new Set<string>()
    for (const r of rows) {
      if (seen.has(r.card_name) || inDeck.has(`${d.id}|${r.card_name}`) || prefs.has(r.card_name)) continue
      if (![...(r.color_identity ?? '')].every((x: string) => (d.color_identity ?? '').includes(x))) continue
      seen.add(r.card_name)
      out.push({ name: r.card_name, deckId: d.id, deck: d.name.split(',')[0], theme: r.theme, inclusion: r.inclusion, oracleId: r.oracle_id, clp: clp(r.usd) })
    }
  }
  out.sort((a, b) => b.inclusion - a.inclusion)
  const drops = await all<any>(event, `SELECT w.card_name, w.base_usd, p.usd FROM wishlist w JOIN prices p ON p.card_name = w.card_name
    WHERE w.user_id = ? AND w.base_usd IS NOT NULL AND p.usd <= w.base_usd * 0.9`, view.id)
  return {
    newCards: out.slice(0, 40),
    drops: drops.map(d => ({ name: d.card_name, baseClp: clp(d.base_usd), clp: clp(d.usd), change: Math.round((d.usd / d.base_usd - 1) * 100) })),
  }
})
