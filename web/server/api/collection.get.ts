// Colección paginada (pensada para 3.000+ cartas): pestañas, filtros, totales, «le sirve a» e historial.
const PAGE = 50
const TABS = ['libres', 'en_mazos', 'todas', 'repetidas', 'sirven', 'historial'] as const
const TYPES: Record<string, string> = { criatura: 'Creature', instantaneo: 'Instant', conjuro: 'Sorcery', artefacto: 'Artifact', encantamiento: 'Enchantment', planeswalker: 'Planeswalker', tierra: 'Land', legendaria: 'Legendary', batalla: 'Battle' }
const ROLES = ['ramp', 'robo', 'removal', 'wipes', 'proteccion', 'tutores', 'counters']

export default defineEventHandler(async (event) => {
  const view = await viewUser(event)
  const qs = getQuery(event)
  const tab = (TABS as readonly string[]).includes(String(qs.tab)) ? String(qs.tab) : 'libres'
  const q = String(qs.q ?? '').trim().slice(0, 60)
  const color = /^[WUBRGC]$/.test(String(qs.color ?? '')) ? String(qs.color) : ''
  const role = ROLES.includes(String(qs.role)) || qs.role === 'ninguna' ? String(qs.role) : ''
  const type = TYPES[String(qs.type ?? '')] ? String(qs.type) : ''
  const sort = ['precio', 'nombre', 'cantidad'].includes(String(qs.sort)) ? String(qs.sort) : 'precio'
  const page = Math.max(1, Math.floor(Number(qs.page) || 1))
  const uid = view.id
  const fx = await latestFx(event)

  const dk = `SELECT dc.name AS name, SUM(dc.quantity) AS q, COUNT(DISTINCT d.id) AS nd, GROUP_CONCAT(d.id || '|' || d.name, ';;') AS decks
    FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id WHERE d.user_id = ? GROUP BY dc.name`
  const basics = [...BASIC_LANDS].map(n => `'${n.replace(/'/g, "''")}'`).join(',')

  // Totales y conteos por pestaña (una sola consulta)
  const totals = await first<any>(event, `WITH dk AS (${dk})
    SELECT
      (SELECT COALESCE(SUM(free_qty), 0) FROM inventory WHERE user_id = ? AND known = 1) AS free,
      (SELECT COALESCE(SUM(q), 0) FROM dk) AS indeck,
      (SELECT COALESCE(SUM(i.free_qty * p.usd), 0) FROM inventory i JOIN prices p ON p.card_name = i.card_name WHERE i.user_id = ? AND i.known = 1) AS usd,
      (SELECT COUNT(*) FROM decks WHERE user_id = ?) AS decks,
      (SELECT COUNT(*) FROM inventory WHERE user_id = ? AND known = 1 AND free_qty > 0) AS n_libres,
      (SELECT COUNT(*) FROM dk WHERE name NOT IN (${basics})) AS n_en_mazos,
      (SELECT COUNT(*) FROM dk WHERE nd > 1 AND name NOT IN (${basics})) AS n_repetidas,
      (SELECT COUNT(DISTINCT s.card_name) FROM suggestions s JOIN decks d ON d.id = s.deck_id JOIN inventory i ON i.user_id = d.user_id AND i.card_name = s.card_name
        WHERE d.user_id = ? AND s.status = 'nueva' AND i.free_qty > 0) AS n_sirven,
      (SELECT COUNT(*) FROM (SELECT card_name FROM inventory WHERE user_id = ? AND known = 1 AND free_qty > 0 UNION SELECT name FROM dk WHERE name NOT IN (${basics}))) AS n_todas,
      (SELECT COUNT(*) FROM collection_log WHERE user_id = ?) AS n_historial,
      (SELECT COALESCE(SUM(ii.quantity), 0) FROM import_items ii JOIN import_batches b ON b.id = ii.batch_id
        WHERE b.user_id = ? AND b.status = 'agregado' AND ii.removed = 0 AND ii.status = 'ok') AS loaded`,
  uid, uid, uid, uid, uid, uid, uid, uid, uid)
  const lotes = await all<any>(event, `SELECT b.id, b.label, b.status, b.created_at, b.photos,
      COALESCE(SUM(CASE WHEN ii.removed = 0 THEN ii.quantity END), 0) AS cards,
      SUM(CASE WHEN ii.removed = 0 AND ii.status = 'duda' THEN 1 ELSE 0 END) AS doubts
    FROM import_batches b LEFT JOIN import_items ii ON ii.batch_id = b.id
    WHERE b.user_id = ? AND b.status = 'pendiente' GROUP BY b.id ORDER BY b.id`, uid)
  const stats = {
    free: totals?.free ?? 0, inDecks: totals?.indeck ?? 0, total: (totals?.free ?? 0) + (totals?.indeck ?? 0),
    valueFreeClp: fx ? Math.round((totals?.usd ?? 0) * fx.clp_per_usd) : null, decks: totals?.decks ?? 0,
    loaded: totals?.loaded ?? 0, target: 3000,
  }
  const counts: Record<string, number> = Object.fromEntries(TABS.map(t => [t, totals?.[`n_${t}`] ?? 0]))

  if (tab === 'historial') {
    const rows = await all<any>(event, `SELECT l.*, b.label FROM collection_log l LEFT JOIN import_batches b ON b.id = l.batch_id
      WHERE l.user_id = ? ORDER BY l.id DESC LIMIT ? OFFSET ?`, uid, PAGE, (page - 1) * PAGE)
    return { tab, stats, counts, lotes, page, pages: Math.max(1, Math.ceil(counts.historial / PAGE)), total: counts.historial, log: rows, rows: [] }
  }

  const base: Record<string, string> = {
    libres: 'SELECT card_name AS name FROM inventory WHERE user_id = ? AND known = 1 AND free_qty > 0',
    en_mazos: `SELECT name FROM dk WHERE name NOT IN (${basics})`,
    repetidas: `SELECT name FROM dk WHERE nd > 1 AND name NOT IN (${basics})`,
    sirven: `SELECT DISTINCT s.card_name AS name FROM suggestions s JOIN decks d ON d.id = s.deck_id JOIN inventory i ON i.user_id = d.user_id AND i.card_name = s.card_name
      WHERE d.user_id = ? AND s.status = 'nueva' AND i.free_qty > 0`,
    todas: `SELECT card_name AS name FROM inventory WHERE user_id = ? AND known = 1 AND free_qty > 0 UNION SELECT name FROM dk WHERE name NOT IN (${basics})`,
  }
  const baseParams: Record<string, unknown[]> = { libres: [uid], en_mazos: [], repetidas: [], sirven: [uid], todas: [uid] }
  const where: string[] = []
  const wp: unknown[] = []
  if (q) { where.push('(b.name LIKE ? OR c.type_line LIKE ? OR c.oracle_text LIKE ?)'); wp.push(`%${q}%`, `%${q}%`, `%${q}%`) }
  if (color === 'C') where.push("COALESCE(c.color_identity, '') = ''")
  else if (color) { where.push('c.color_identity LIKE ?'); wp.push(`%${color}%`) }
  if (type) { where.push('c.type_line LIKE ?'); wp.push(`%${TYPES[type]}%`) }
  if (role === 'ninguna') where.push("COALESCE(c.roles_override, c.roles, '[]') = '[]'")
  else if (role) { where.push('COALESCE(c.roles_override, c.roles) LIKE ?'); wp.push(`%"${role}"%`) }
  const order = sort === 'nombre' ? 'b.name' : sort === 'cantidad' ? 'COALESCE(inv.free, 0) DESC, b.name' : 'p.usd IS NULL, p.usd DESC, b.name'
  const from = `WITH dk AS (${dk}), inv AS (SELECT card_name AS name, free_qty AS free FROM inventory WHERE user_id = ? AND known = 1), b AS (${base[tab]})
    SELECT %COLS% FROM b LEFT JOIN inv ON inv.name = b.name LEFT JOIN dk ON dk.name = b.name
      LEFT JOIN cards c ON c.name = b.name LEFT JOIN prices p ON p.card_name = b.name
    ${where.length ? 'WHERE ' + where.join(' AND ') : ''}`
  const params = [uid, uid, ...baseParams[tab]!, ...wp]
  const total = (await first<{ n: number }>(event, from.replace('%COLS%', 'COUNT(*) AS n'), ...params))?.n ?? 0
  const rows = await all<any>(event, from.replace('%COLS%', `b.name, COALESCE(inv.free, 0) AS free, COALESCE(dk.q, 0) AS indeck, dk.decks,
      c.oracle_id, c.type_line, c.mana_cost, c.oracle_text, c.game_changer, c.color_identity, COALESCE(c.roles_override, c.roles) AS roles, p.usd`) + ` ORDER BY ${order} LIMIT ? OFFSET ?`,
  ...params, PAGE, (page - 1) * PAGE)
  // «Le sirve a»: sugerencias abiertas de estas cartas (máximo 50 nombres por consulta)
  const names = rows.map(r => r.name)
  const serves = names.length ? await all<any>(event, `SELECT s.card_name, s.gain, d.id AS deck_id, d.name AS deck FROM suggestions s JOIN decks d ON d.id = s.deck_id
    WHERE d.user_id = ? AND s.status = 'nueva' AND s.card_name IN (${names.map(() => '?').join(',')}) ORDER BY s.gain DESC`, uid, ...names) : []
  const serveMap = new Map<string, any[]>()
  for (const s of serves) serveMap.set(s.card_name, [...(serveMap.get(s.card_name) ?? []), { deckId: s.deck_id, deck: s.deck, gain: s.gain }])
  return {
    tab, stats, counts, lotes, page, pages: Math.max(1, Math.ceil(total / PAGE)), total,
    rows: rows.map(r => ({
      name: r.name, free: r.free, inDecks: r.indeck, oracleId: r.oracle_id, type: r.type_line, manaCost: r.mana_cost, text: r.oracle_text, gameChanger: !!r.game_changer, colors: r.color_identity ?? '',
      roles: parseJSON<string[]>(r.roles, []),
      decks: (r.decks ? String(r.decks).split(';;') : []).map((x: string) => { const [id, ...n] = x.split('|'); return { id: Number(id), name: n.join('|') } }),
      clp: r.usd != null && fx ? Math.round(r.usd * fx.clp_per_usd) : null,
      serves: (serveMap.get(r.name) ?? []).slice(0, 2),
    })),
  }
})
