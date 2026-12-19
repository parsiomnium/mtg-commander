// Opciones para una función del mazo (?role=robo), en dos listas: `collection` = cartas propias (libres o en otros mazos)
// con esa función y los colores del mazo, estén o no en EDHREC; `options` = de EDHREC que no se tienen (para comprar).
// Con sus datos generales y de las estrategias elegidas y su precio. Solo datos: decide ella.
const ROLE_KEYS = ['ramp', 'robo', 'removal', 'wipes', 'proteccion', 'tutores', 'counters']

export default defineEventHandler(async (event) => {
  const id = Number(getRouterParam(event, 'id'))
  const role = String(getQuery(event).role ?? '')
  if (!ROLE_KEYS.includes(role)) throw createError({ statusCode: 400, statusMessage: 'Función inválida' })
  const deck = await first<any>(event, 'SELECT * FROM decks WHERE id = ?', id)
  if (!deck) throw createError({ statusCode: 404, statusMessage: 'Mazo no encontrado' })
  const commanders = parseJSON<string[]>(deck.commanders, [])
  const slug = commanders[0] ? slugify(commanders[0]) : ''
  const identity = new Set<string>((deck.color_identity ?? '').split(''))

  const CARD = `c.name, c.oracle_id, c.color_identity, c.roles, c.roles_override, c.legal_commander, c.type_line, c.oracle_text, p.usd`
  const [chosenRows, general, themeRows, decksRows, inventory, prefs, history, fx, mineRows, ownedRows] = await Promise.all([
    all<any>(event, `SELECT dt.theme, COALESCE(t.name, dt.theme) AS name FROM deck_themes dt
      LEFT JOIN edhrec_themes t ON t.slug = ? AND t.theme = dt.theme WHERE dt.deck_id = ? ORDER BY dt.theme`, slug, id),
    all<any>(event, `SELECT e.card_name, e.inclusion, e.synergy, ${CARD} FROM edhrec_cards e
      JOIN cards c ON c.name = e.card_name LEFT JOIN prices p ON p.card_name = e.card_name WHERE e.slug = ?`, slug),
    all<any>(event, `SELECT tc.theme, tc.card_name, tc.inclusion, tc.synergy, ${CARD} FROM edhrec_theme_cards tc
      JOIN deck_themes dt ON dt.theme = tc.theme AND dt.deck_id = ?
      JOIN cards c ON c.name = tc.card_name LEFT JOIN prices p ON p.card_name = tc.card_name WHERE tc.slug = ?`, id, slug),
    all<any>(event, `SELECT dc.name AS card, d.id, d.name FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id WHERE d.user_id = ?`, deck.user_id),
    all<any>(event, 'SELECT card_name, free_qty, known FROM inventory WHERE user_id = ?', deck.user_id),
    all<any>(event, 'SELECT card_name FROM card_prefs WHERE user_id = ?', deck.user_id),
    all<any>(event, `SELECT ch.card_name, ch.direction, ch.created_at, d.name AS deck FROM changes ch JOIN decks d ON d.id = ch.deck_id WHERE d.user_id = ? ORDER BY ch.id DESC`, deck.user_id),
    latestFx(event),
    all<any>(event, `SELECT dc.name AS card_name, ${CARD}, e.inclusion, e.synergy FROM decks d
      JOIN deck_cards dc ON dc.version_id = d.current_version_id AND dc.section = 'main'
      JOIN cards c ON c.name = dc.name LEFT JOIN prices p ON p.card_name = c.name
      LEFT JOIN edhrec_cards e ON e.slug = ? AND e.card_name = c.name WHERE d.id = ?`, slug, id),
    all<any>(event, `SELECT ${CARD} FROM cards c LEFT JOIN prices p ON p.card_name = c.name
      WHERE c.name IN (SELECT card_name FROM inventory WHERE user_id = ? AND known = 1 AND free_qty > 0
        UNION SELECT dc.name FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id WHERE d.user_id = ? AND d.id <> ?)`, deck.user_id, deck.user_id, id),
  ])
  const themes = chosenRows.map(t => ({ theme: t.theme, name: t.name }))
  const hasRole = (c: any) => {
    try { return (JSON.parse(c.roles_override || c.roles || '[]') as string[]).includes(role) } catch { return false }
  }
  const legal = (c: any) => c.legal_commander !== 0 && [...(c.color_identity ?? '')].every(x => identity.has(x))
  const inDeck = new Set(decksRows.filter(r => r.id === id).map(r => r.card))
  const disliked = new Set(prefs.map(p => p.card_name))
  const clp = (usd: number | null) => (usd && fx ? Math.round(usd * fx.clp_per_usd) : null)
  const themeStats = new Map<string, Record<string, { inclusion: number, synergy: number }>>()
  for (const r of themeRows) {
    const m = themeStats.get(r.card_name) ?? {}
    m[r.theme] = { inclusion: r.inclusion, synergy: r.synergy }
    themeStats.set(r.card_name, m)
  }
  const where = (name: string) => {
    const decks = decksRows.filter(r => r.card === name && r.id !== id).map(r => r.name.split(',')[0])
    const inv = inventory.find(i => i.card_name === name)
    const free = inv?.known && inv.free_qty > 0 ? inv.free_qty : 0
    const out = history.find(h => h.card_name === name && h.direction === 'out')
    return { decks, free, removedFrom: out ? out.deck.split(',')[0] : null }
  }
  const deckIds = new Map(decksRows.map(r => [r.name.split(',')[0], r.id]))
  const row = (c: any, gen: any) => ({
    name: c.name, oracleId: c.oracle_id, type: c.type_line, text: c.oracle_text,
    inclusion: gen?.inclusion ?? null, synergy: gen?.synergy ?? null,
    themes: Object.fromEntries(themes.map(t => [t.theme, themeStats.get(c.name)?.[t.theme]?.inclusion ?? null])),
    clp: clp(c.usd), ...where(c.name),
  })
  const owns = (name: string) => { const w = where(name); return w.free > 0 || w.decks.length > 0 }

  const seen = new Set<string>()
  const options: any[] = []
  const genByName = new Map(general.map(g => [g.card_name, g]))
  for (const c of [...general, ...themeRows]) {
    if (seen.has(c.name)) continue
    seen.add(c.name)
    if (inDeck.has(c.name) || disliked.has(c.name) || commanders.includes(c.name) || !hasRole(c) || !legal(c) || owns(c.name)) continue
    options.push(row(c, genByName.get(c.name)))
  }
  const isLand = (c: any) => /\bLand\b/.test(c.type_line ?? '')
  const collection = ownedRows
    .filter(c => !inDeck.has(c.name) && !disliked.has(c.name) && !commanders.includes(c.name) && hasRole(c) && legal(c) && !isLand(c))
    .map((c) => {
      const r = row(c, genByName.get(c.name))
      return { ...r, deckIds: r.decks.map((d: string) => deckIds.get(d)).filter(Boolean) }
    })
    .sort((a, b) => (b.free > 0 ? 1 : 0) - (a.free > 0 ? 1 : 0) || (b.inclusion ?? -1) - (a.inclusion ?? -1) || a.name.localeCompare(b.name))
  const best = (o: any) => Math.max(o.inclusion ?? 0, ...Object.values<number | null>(o.themes).map(v => v ?? 0))
  options.sort((a, b) => best(b) - best(a))

  const mine = mineRows.filter(hasRole).map(c => row(c, c)).sort((a, b) => (a.inclusion ?? 0) - (b.inclusion ?? 0))
  return { role, themes, options: options.slice(0, 30), collection, mine }
})
