import type { H3Event } from 'h3'

// Completa en D1 las cartas que aún no están, consultando Scryfall desde el Worker.
// Las funciones (roles) llegan con el job diario.

const UA = 'mtg-commander-analyzer/1.0 (+https://github.com/parsiomnium/mtg-commander)'
const ORDER = 'WUBRG'
const ordered = (arr: string[] | undefined) => ORDER.split('').filter(c => (arr ?? []).includes(c)).join('')

interface ScryCard {
  oracle_id?: string, name: string, mana_cost?: string, cmc?: number, type_line?: string,
  color_identity?: string[], produced_mana?: string[], game_changer?: boolean,
  legalities?: Record<string, string>, image_uris?: { normal?: string }, scryfall_uri?: string,
  card_faces?: { oracle_id?: string, mana_cost?: string, type_line?: string, image_uris?: { normal?: string } }[]
  prices?: { usd?: string | null }
}

export async function resolveNames(event: H3Event, names: string[]): Promise<Map<string, string>> {
  const map = new Map<string, string>()
  const unique = [...new Set(names)]
  // D1 acepta máximo 100 parámetros por consulta: 45 nombres × 2 = 90
  for (let i = 0; i < unique.length; i += 45) {
    const part = unique.slice(i, i + 45)
    const ph = part.map(() => '?').join(',')
    const rows = await all<{ name: string, oracle_id: string }>(event,
      `SELECT name, oracle_id FROM cards WHERE name IN (${ph}) UNION ALL SELECT name, oracle_id FROM card_names WHERE name IN (${ph})`,
      ...part, ...part)
    for (const r of rows) map.set(r.name, r.oracle_id)
  }
  return map
}

/** Busca en Scryfall los nombres que faltan y los guarda. Devuelve los no encontrados. */
export async function ensureCards(event: H3Event, names: string[]): Promise<string[]> {
  const known = await resolveNames(event, names)
  const todo = [...new Set(names)].filter(n => !known.has(n) && !BASIC_LANDS.has(n))
  const notFound: string[] = []
  const ts = nowIso()
  const firstPass = await storeBatch(event, todo, ts)
  // Cartas partidas o de dos caras: reintenta con la primera cara y guarda el nombre original como alias.
  const split = firstPass.filter(n => n.includes(' // '))
  notFound.push(...firstPass.filter(n => !n.includes(' // ')))
  if (split.length) {
    const second = await storeBatch(event, split.map(n => n.split(' // ')[0]!), ts)
    const ids = await resolveNames(event, split.map(n => n.split(' // ')[0]!))
    const aliases = split.filter(n => ids.has(n.split(' // ')[0]!))
    await batch(event, aliases.map(n => ({ sql: 'INSERT INTO card_names (name, oracle_id) VALUES (?, ?) ON CONFLICT(name) DO NOTHING', params: [n, ids.get(n.split(' // ')[0]!)] })))
    notFound.push(...split.filter(n => !ids.has(n.split(' // ')[0]!)))
    void second
  }
  return notFound
}

/**
 * POST a Scryfall con reintentos: Scryfall limita por IP y los Workers comparten IP, así que a veces responde 429.
 * Devuelve null si sigue ocupado tras 4 intentos.
 */
async function scryfallPost(path: string, body: unknown): Promise<Response | null> {
  for (let i = 0; i < 4; i++) {
    const res = await fetch('https://api.scryfall.com' + path, {
      method: 'POST',
      headers: { 'User-Agent': UA, Accept: 'application/json', 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    if (res.status !== 429 && res.status !== 503) return res
    const wait = Number(res.headers.get('Retry-After')) * 1000 || 400 * 2 ** i
    await new Promise(r => setTimeout(r, Math.min(wait, 3000)))
  }
  return null
}

/**
 * Nombre aproximado → nombre real: primero en la colección del perfil (cartas sueltas o en mazos), luego Scryfall «fuzzy».
 * Sirve para «sp/dr, piloted peny» → «SP//dr, Piloted by Peni».
 */
export async function fuzzyName(event: H3Event, q: string, userId?: number): Promise<string | null> {
  const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9]+/g, '')
  const n = norm(q)
  if (userId && n.length >= 3) {
    const rows = await all<{ name: string }>(event, `SELECT card_name AS name FROM inventory WHERE user_id = ? UNION
      SELECT dc.name FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id WHERE d.user_id = ?`, userId, userId)
    const words = q.toLowerCase().split(/[^a-z0-9]+/).filter(w => w.length >= 2)
    const hit = rows.find(r => norm(r.name) === n)
      ?? rows.find(r => norm(r.name).startsWith(n))
      ?? rows.find(r => words.length > 1 && words.filter(w => norm(r.name).includes(w)).length >= words.length - 1)
    if (hit) return hit.name
  }
  // Nombre impreso en español (u otro idioma): alias guardados y Scryfall multilingüe
  const alias = await first<{ name: string }>(event, `SELECT c.name FROM card_names cn JOIN cards c ON c.oracle_id = cn.oracle_id
    WHERE LOWER(cn.name) = LOWER(?) LIMIT 1`, q)
  if (alias) return alias.name
  try {
    const sp = new URLSearchParams({ q: `"${q.replace(/"/g, '')}" lang:es`, include_multilingual: 'true', unique: 'cards' })
    const res = await fetch(`https://api.scryfall.com/cards/search?${sp}`, { headers: { 'User-Agent': UA, Accept: 'application/json' } })
    if (res.ok) {
      const names = [...new Set((((await res.json()) as any)?.data ?? []).map((c: any) => c.name))]
      if (names.length === 1) return names[0] as string
    }
  } catch { /* sigue con fuzzy */ }
  for (let i = 0; i < 3; i++) {
    const res = await fetch(`https://api.scryfall.com/cards/named?fuzzy=${encodeURIComponent(q)}`, { headers: { 'User-Agent': UA, Accept: 'application/json' } })
    if (res.status === 429 || res.status === 503) { await new Promise(r => setTimeout(r, 400 * 2 ** i)); continue }
    if (!res.ok) return null
    return ((await res.json()) as any)?.name ?? null
  }
  return null
}

/** Nombres que no se pudieron revisar porque Scryfall estaba ocupado (se aceptan; el job diario los completa). */
const pending: string[] = []
export function takePendingNames() { return pending.splice(0) }

async function storeBatch(event: H3Event, todo: string[], ts: string): Promise<string[]> {
  const notFound: string[] = []
  for (let i = 0; i < todo.length; i += 75) {
    const chunk = todo.slice(i, i + 75)
    const res = await scryfallPost('/cards/collection', { identifiers: chunk.map(name => ({ name })) })
    if (!res) { pending.push(...chunk); continue } // Scryfall ocupado: se completa en el próximo análisis
    if (!res.ok) throw createError({ statusCode: 502, statusMessage: `Scryfall respondió ${res.status}` })
    const body = await res.json() as { data: ScryCard[], not_found: { name?: string }[] }
    for (const nf of body.not_found ?? []) if (nf.name) notFound.push(nf.name)
    const stmts: { sql: string, params: unknown[] }[] = []
    for (const c of body.data ?? []) {
      const front = c.card_faces?.[0]
      const oid = c.oracle_id ?? front?.oracle_id
      if (!oid) continue
      const frontType = front?.type_line ?? c.type_line ?? ''
      stmts.push({
        sql: `INSERT INTO cards (oracle_id, name, mana_cost, cmc, type_line, color_identity, produced_mana, is_land,
              game_changer, legal_commander, image_url, scryfall_uri, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
              ON CONFLICT(oracle_id) DO NOTHING`,
        params: [oid, c.name, c.mana_cost ?? (c.card_faces ?? []).map(f => f.mana_cost ?? '').join(' // '), c.cmc ?? 0,
          c.type_line ?? '', ordered(c.color_identity), ordered(c.produced_mana), frontType.split('—')[0]!.includes('Land') ? 1 : 0,
          isGameChanger(c.name, c.game_changer) ? 1 : 0, ['legal', 'restricted'].includes(c.legalities?.commander ?? '') ? 1 : 0,
          c.image_uris?.normal ?? front?.image_uris?.normal ?? null, c.scryfall_uri ?? null, ts],
      })
      if (c.name.includes(' // ')) {
        for (const alias of [c.name.split(' // ')[0]!, c.name.replace(' // ', '/')]) {
          stmts.push({ sql: 'INSERT INTO card_names (name, oracle_id) VALUES (?, ?) ON CONFLICT(name) DO NOTHING', params: [alias, oid] })
        }
      }
      const usd = Number(c.prices?.usd)
      if (usd > 0) {
        stmts.push({ sql: 'INSERT INTO prices (card_name, usd, source, updated_at) VALUES (?,?,?,?) ON CONFLICT(card_name) DO NOTHING', params: [c.name, usd, 'scryfall', ts] })
      }
    }
    await batch(event, stmts)
  }
  return notFound
}

/**
 * Lee la lista y traduce nombres alternativos (p. ej. cartas de Avatar o Godzilla: «Lifelong Friendship» = Eladamri's Call)
 * a su nombre de reglas, usando la edición y el número que trae la línea de Moxfield. Así EDHREC, precios y funciones calzan.
 */
export async function parseAndResolve(event: H3Event, text: string) {
  const parsed = parseDecklist(text)
  const printings = new Map<string, { set: string, collector_number: string }>()
  for (const raw of text.split('\n')) {
    const m = /^\s*\d+\s*x?\s+(.+?)\s+\(([A-Za-z0-9]{2,6})\)\s+(\S+)/i.exec(raw)
    if (m) printings.set(normalizeName(m[1]!), { set: m[2]!.toLowerCase(), collector_number: m[3]! })
  }
  const names = Object.keys(allCards(parsed)).filter(n => !BASIC_LANDS.has(n))
  const known = await resolveNames(event, names)
  const unknown = names.filter(n => !known.has(n) && printings.has(n))
  const renamed: Record<string, string> = {}
  for (let i = 0; i < unknown.length; i += 75) {
    const chunk = unknown.slice(i, i + 75)
    const res = await scryfallPost('/cards/collection', { identifiers: chunk.map(n => printings.get(n)!) })
    if (!res?.ok) continue
    const body = await res.json() as { data: any[] }
    for (const c of body.data ?? []) {
      const p = chunk.find(n => { const q = printings.get(n)!; return q.set === c.set && q.collector_number === c.collector_number })
      if (p && c.name && c.name !== p) renamed[p] = c.name
    }
  }
  if (Object.keys(renamed).length) {
    const fix = (n: string) => renamed[n] ?? n
    parsed.commanders = parsed.commanders.map(fix)
    const main: Record<string, number> = {}
    for (const [n, q] of Object.entries(parsed.main)) main[fix(n)] = (main[fix(n)] ?? 0) + q
    parsed.main = main
  }
  return { parsed, renamed }
}
