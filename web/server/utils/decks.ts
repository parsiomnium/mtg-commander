import type { H3Event } from 'h3'
import type { DeckCard } from './analysis'

export interface DeckRow {
  id: number, slug: string, name: string, commanders: string, color_identity: string, tier: string,
  bracket_override: number | null, current_version_id: number | null, created_at: string, updated_at: string
}

const CARD_COLS = `c.oracle_id, c.mana_cost, c.cmc, c.type_line, c.color_identity, c.produced_mana, c.is_land,
  c.game_changer, c.roles, c.roles_override, c.image_url, c.scryfall_uri, c.oracle_text`

/** Cartas de la versión actual de un mazo, con sus datos (null si aún no están en D1). */
export async function deckCards(event: H3Event, deckId: number): Promise<DeckCard[]> {
  const rows = await all<any>(event, `
    SELECT dc.name AS deck_name, dc.quantity, dc.section, ${CARD_COLS}, c.name AS card_name, p.usd, p.source AS price_source
    FROM decks d
    JOIN deck_cards dc ON dc.version_id = d.current_version_id
    LEFT JOIN card_names cn ON cn.name = dc.name
    LEFT JOIN cards c ON c.oracle_id = COALESCE(dc.oracle_id, (SELECT oracle_id FROM cards WHERE name = dc.name), cn.oracle_id)
    LEFT JOIN prices p ON p.card_name = c.name
    WHERE d.id = ?
    ORDER BY dc.section DESC, dc.name`, deckId)
  return rows.map(r => ({
    name: r.deck_name, quantity: r.quantity, section: r.section,
    card: r.oracle_id ? { ...r, name: r.card_name } : null,
  }))
}

export async function latestFx(event: H3Event): Promise<{ date: string, clp_per_usd: number } | null> {
  return first(event, 'SELECT date, clp_per_usd FROM fx_rates ORDER BY date DESC LIMIT 1')
}

export async function currentList(event: H3Event, deckId: number): Promise<Record<string, number>> {
  const rows = await all<{ name: string, quantity: number }>(event,
    'SELECT dc.name, dc.quantity FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id WHERE d.id = ?', deckId)
  return Object.fromEntries(rows.map(r => [r.name, r.quantity]))
}

interface SaveInput { userId: number, deckId?: number | null, text: string, tier?: string, reasons?: Record<string, string>, note?: string }

/** Guarda una versión nueva: historial, motivos e inventario de copias libres. */
export async function saveDeckVersion(event: H3Event, input: SaveInput) {
  const { parsed } = await parseAndResolve(event, input.text)
  if (!parsed.commanders.length) {
    throw createError({ statusCode: 400, statusMessage: 'No encontré el comandante: debe ir al final, separado por una línea en blanco.' })
  }
  const notFound = await ensureCards(event, [...Object.keys(allCards(parsed))])
  const ts = nowIso()
  // La persona 1 mantiene sus enlaces; las demás llevan prefijo para no chocar.
  const slug = (input.userId === 1 ? '' : `u${input.userId}-`) + slugify(parsed.commanders[0]!)
  let deck = input.deckId
    ? await first<DeckRow>(event, 'SELECT * FROM decks WHERE id = ? AND user_id = ?', input.deckId, input.userId)
    : await first<DeckRow>(event, 'SELECT * FROM decks WHERE slug = ? AND user_id = ?', slug, input.userId)
  const old = deck ? await currentList(event, deck.id) : {}
  const changes = diffCards(old, allCards(parsed))
  if (deck && !Object.keys(changes.added).length && !Object.keys(changes.removed).length) {
    return { deckId: deck.id, status: 'sin cambios', added: {}, removed: {}, notFound }
  }
  const ids = await resolveNames(event, parsed.commanders)
  const identityRows = await all<{ color_identity: string }>(event,
    `SELECT color_identity FROM cards WHERE oracle_id IN (${parsed.commanders.map(() => '?').join(',')})`,
    ...parsed.commanders.map(c => ids.get(c) ?? ''))
  const identity = 'WUBRG'.split('').filter(c => identityRows.some(r => r.color_identity.includes(c))).join('')

  if (!deck) {
    await run(event, 'INSERT INTO decks (user_id, slug, name, commanders, color_identity, tier, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)',
      input.userId, slug, parsed.commanders.join(' & '), JSON.stringify(parsed.commanders), identity,
      input.tier === 'principal' ? 'principal' : 'secundario', ts, ts)
    deck = (await first<DeckRow>(event, 'SELECT * FROM decks WHERE slug = ?', slug))!
  }
  const version = await first<{ id: number }>(event,
    'INSERT INTO deck_versions (deck_id, raw_text, note, created_at) VALUES (?,?,?,?) RETURNING id',
    deck.id, input.text, input.note ?? null, ts)
  const vid = version!.id
  const allIds = await resolveNames(event, Object.keys(allCards(parsed)))
  const rows: unknown[][] = [
    ...Object.entries(parsed.main).map(([n, q]) => [vid, n, allIds.get(n) ?? null, q, 'main']),
    ...parsed.commanders.map(c => [vid, c, allIds.get(c) ?? null, 1, 'commander']),
  ]
  const stmts = insertMany('deck_cards', ['version_id', 'name', 'oracle_id', 'quantity', 'section'], rows)
  const reasons = input.reasons ?? {}
  if (Object.keys(old).length) {
    const ch = [
      ...Object.entries(changes.added).map(([n, q]) => [deck!.id, vid, n, 'in', q, reasons[n] || null, ts]),
      ...Object.entries(changes.removed).map(([n, q]) => [deck!.id, vid, n, 'out', q, reasons[n] || null, ts]),
    ]
    stmts.push(...insertMany('changes', ['deck_id', 'version_id', 'card_name', 'direction', 'quantity', 'reason', 'created_at'], ch))
    // Inventario: lo que sale queda como copia libre; lo que entra usa una copia libre si la hay.
    for (const [n, q] of Object.entries(changes.removed)) {
      if (BASIC_LANDS.has(n)) continue
      stmts.push({ sql: `INSERT INTO inventory (user_id, card_name, free_qty, known, source, updated_at) VALUES (?,?,?,1,'salida',?)
        ON CONFLICT(user_id, card_name) DO UPDATE SET free_qty = inventory.free_qty + excluded.free_qty, known = 1, updated_at = excluded.updated_at`, params: [input.userId, n, q, ts] })
    }
    for (const [n, q] of Object.entries(changes.added)) {
      if (BASIC_LANDS.has(n)) continue
      stmts.push({ sql: 'UPDATE inventory SET free_qty = MAX(0, free_qty - ?), updated_at = ? WHERE user_id = ? AND card_name = ? AND free_qty > 0', params: [q, ts, input.userId, n] })
    }
  }
  stmts.push({ sql: 'UPDATE decks SET current_version_id = ?, color_identity = COALESCE(NULLIF(?, \'\'), color_identity), updated_at = ? WHERE id = ?', params: [vid, identity, ts, deck.id] })
  await batch(event, stmts)
  return { deckId: deck.id, status: Object.keys(old).length ? 'actualizado' : 'creado', added: changes.added, removed: changes.removed, notFound }
}

/** Datos de cartas por nombre (incluye nombres alternativos), para enriquecer listas. */
export async function cardsByName(event: H3Event, names: string[]): Promise<Map<string, { oracle_id: string, oracle_text: string | null, type_line: string }>> {
  const out = new Map<string, { oracle_id: string, oracle_text: string | null, type_line: string }>()
  const unique = [...new Set(names)]
  for (let i = 0; i < unique.length; i += 45) {
    const part = unique.slice(i, i + 45)
    const ph = part.map(() => '?').join(',')
    const rows = await all<any>(event, `
      SELECT c.name AS key, c.oracle_id, c.oracle_text, c.type_line FROM cards c WHERE c.name IN (${ph})
      UNION ALL
      SELECT cn.name AS key, c.oracle_id, c.oracle_text, c.type_line FROM card_names cn JOIN cards c ON c.oracle_id = cn.oracle_id WHERE cn.name IN (${ph})`,
    ...part, ...part)
    for (const r of rows) out.set(r.key, { oracle_id: r.oracle_id, oracle_text: r.oracle_text, type_line: r.type_line })
  }
  return out
}
