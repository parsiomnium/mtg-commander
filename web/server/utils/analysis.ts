// Análisis inmediato de un mazo con los datos de cartas ya guardados en D1.
import { probAtLeast } from './hypergeo.ts'

export interface CardData {
  name: string
  mana_cost: string | null
  cmc: number
  type_line: string
  color_identity: string
  produced_mana: string
  is_land: number
  game_changer: number
  roles: string
  roles_override: string | null
  oracle_id?: string
  oracle_text?: string | null
}

export interface DeckCard { name: string, quantity: number, section: string, card: CardData | null }

export const ROLE_KEYS = ['ramp', 'robo', 'removal', 'wipes', 'proteccion', 'tutores', 'counters'] as const
export const ROLE_LABELS: Record<string, string> = {
  ramp: 'Ramp', robo: 'Robo', removal: 'Removal', wipes: 'Wipes',
  proteccion: 'Protección', tutores: 'Tutores', counters: 'Counters',
}
const WUBRG = ['W', 'U', 'B', 'R', 'G'] as const

export function cardRoles(card: CardData | null): string[] {
  if (!card) return []
  try {
    const roles = JSON.parse(card.roles_override || card.roles || '[]') as string[]
    return roles.filter(r => (ROLE_KEYS as readonly string[]).includes(r))
  } catch { return [] }
}

export function pips(manaCost: string | null): Record<string, number> {
  const out: Record<string, number> = {}
  for (const m of (manaCost ?? '').matchAll(/\{([^}]+)\}/g)) {
    const parts = m[1]!.split('/').filter(p => 'WUBRG'.includes(p) && p.length === 1)
    for (const p of parts) out[p] = (out[p] ?? 0) + 1 / parts.length
  }
  return out
}

export function computeCurve(cards: DeckCard[]) {
  const buckets = [0, 0, 0, 0, 0, 0, 0, 0]
  let total = 0, n = 0, lands = 0
  for (const c of cards) {
    // Las tierras básicas no se descargan de Scryfall: se cuentan por nombre.
    if (!c.card) { if (BASIC_PRODUCES[c.name] !== undefined) lands += c.quantity; continue }
    if (c.card.is_land) { lands += c.quantity; continue }
    const cmc = Math.floor(c.card.cmc || 0)
    buckets[Math.min(cmc, 7)]! += c.quantity
    total += cmc * c.quantity
    n += c.quantity
  }
  return { buckets, spells: n, lands, avg: n ? Math.round((total / n) * 100) / 100 : 0 }
}

const BASIC_PRODUCES: Record<string, string> = {
  Plains: 'W', Island: 'U', Swamp: 'B', Mountain: 'R', Forest: 'G', Wastes: 'C',
  'Snow-Covered Plains': 'W', 'Snow-Covered Island': 'U', 'Snow-Covered Swamp': 'B', 'Snow-Covered Mountain': 'R', 'Snow-Covered Forest': 'G',
}

/** Fuentes de color (tierras que producen cada color) frente a símbolos de coste, en %. */
export function computeColors(cards: DeckCard[], identity: string) {
  const colors = WUBRG.filter(c => identity.includes(c))
  const sources: Record<string, number> = {}
  const symbols: Record<string, number> = {}
  for (const c of cards) {
    if (!c.card) {
      const col = BASIC_PRODUCES[c.name]
      if (col && colors.includes(col as any)) sources[col] = (sources[col] ?? 0) + c.quantity
      continue
    }
    if (c.card.is_land) {
      for (const col of colors) if (c.card.produced_mana.includes(col)) sources[col] = (sources[col] ?? 0) + c.quantity
    } else if (c.section !== 'commander') {
      const p = pips(c.card.mana_cost)
      for (const col of colors) if (p[col]) symbols[col] = (symbols[col] ?? 0) + p[col]! * c.quantity
    }
  }
  const sum = (o: Record<string, number>) => Object.values(o).reduce((a, b) => a + b, 0) || 1
  const sTot = sum(sources), yTot = sum(symbols)
  return colors.map(col => ({
    color: col,
    sources: sources[col] ?? 0,
    symbols: Math.round((symbols[col] ?? 0) * 10) / 10,
    sourcesPct: Math.round(((sources[col] ?? 0) / sTot) * 100),
    symbolsPct: Math.round(((symbols[col] ?? 0) / yTot) * 100),
  }))
}

export interface RoleRange { lo: number, hi: number, sources: number }

/** Funciones del mazo frente a lo normal. `ranges`: mínimo y máximo entre el mazo promedio general y los de cada estrategia. */
export function computeRoles(cards: DeckCard[], averages: Record<string, number>, ranges: Record<string, RoleRange> = {}) {
  const have: Record<string, number> = Object.fromEntries(ROLE_KEYS.map(k => [k, 0]))
  const members: Record<string, string[]> = Object.fromEntries(ROLE_KEYS.map(k => [k, []]))
  const split = { ramp: { cheap: 0, pricey: 0 }, robo: { engine: 0, once: 0 } }
  for (const c of cards) {
    const roles = cardRoles(c.card)
    for (const r of roles) {
      have[r]! += c.quantity
      members[r]!.push(c.name)
    }
    if (!c.card) continue
    // Ramp barato (2 o menos) / caro; robo motor (permanente, repite) / de una vez (instantáneo o conjuro)
    if (roles.includes('ramp')) split.ramp[(c.card.cmc ?? 0) <= 2 ? 'cheap' : 'pricey'] += c.quantity
    if (roles.includes('robo')) split.robo[/Instant|Sorcery/.test(c.card.type_line ?? '') ? 'once' : 'engine'] += c.quantity
  }
  return ROLE_KEYS.map(k => ({
    key: k, label: ROLE_LABELS[k]!, have: have[k]!, avg: averages[k] ?? null,
    lo: ranges[k]?.lo ?? null, hi: ranges[k]?.hi ?? null, rangeSources: ranges[k]?.sources ?? 0,
    deficit: averages[k] ? have[k]! < averages[k]! : false, cards: members[k]!,
    split: k === 'ramp' ? { a: split.ramp.cheap, aLabel: 'barato (≤2)', b: split.ramp.pricey, bLabel: 'caro (3+)' }
      : k === 'robo' ? { a: split.robo.engine, aLabel: 'motor (repite)', b: split.robo.once, bLabel: 'de una vez' } : null,
  }))
}

/** Rango por función: mínimo y máximo entre los mazos promedio (general + estrategias de EDHREC). */
export function roleRanges(general: Record<string, number>, themes: Record<string, number>[]): Record<string, RoleRange> {
  const all = [general, ...themes].filter(o => o && Object.keys(o).length)
  return Object.fromEntries(ROLE_KEYS.map(k => {
    const vals = all.map(o => o[k]).filter((v): v is number => typeof v === 'number')
    return [k, { lo: vals.length ? Math.min(...vals) : 0, hi: vals.length ? Math.max(...vals) : 0, sources: vals.length }]
  }))
}

/**
 * Base de maná. Fuentes = tierras (y básicas) que dan el color. «Necesitas» = fuentes para lanzar a tiempo, el 90 % de
 * las veces, la carta más exigente de ese color: probabilidad exacta de ver tantas fuentes como símbolos entre las
 * 7 + T cartas vistas en el turno T (= su coste; en mesa multijugador se roba desde el turno 1). Sin contar mulligan ni ramp.
 * Tierras sugeridas: fórmula de Frank Karsten para 99 cartas (31,42 + 3,13 × coste medio − 0,28 × ramp/robo baratos).
 */
export function computeManaBase(cards: DeckCard[], identity: string) {
  const colors = WUBRG.filter(c => identity.includes(c))
  const lib = Math.max(1, cards.filter(c => c.section !== 'commander').reduce((a, c) => a + c.quantity, 0))
  const sources: Record<string, number> = {}
  const rocks: Record<string, number> = {}
  let lands = 0, mvSum = 0, nonland = 0, cheap = 0
  for (const c of cards) {
    if (c.section === 'commander') continue
    if (!c.card) {
      const col = BASIC_PRODUCES[c.name]
      if (col !== undefined) { lands += c.quantity; if (colors.includes(col as any)) sources[col] = (sources[col] ?? 0) + c.quantity }
      continue
    }
    if (c.card.is_land) {
      lands += c.quantity
      for (const col of colors) if ((c.card.produced_mana ?? '').includes(col)) sources[col] = (sources[col] ?? 0) + c.quantity
      continue
    }
    nonland += c.quantity
    mvSum += (c.card.cmc ?? 0) * c.quantity
    const roles = cardRoles(c.card)
    if ((c.card.cmc ?? 0) <= 2 && (roles.includes('ramp') || roles.includes('robo'))) cheap += c.quantity
    if ((c.card.cmc ?? 0) <= 2) for (const col of colors) if ((c.card.produced_mana ?? '').includes(col)) rocks[col] = (rocks[col] ?? 0) + c.quantity
  }
  const needFor = (pipCount: number, turn: number) => {
    for (let s = pipCount; s <= lib; s++) if (probAtLeast(lib, s, 7 + turn, pipCount) >= 0.9) return s
    return lib
  }
  const perColor = colors.map((col) => {
    let need = 0, card: string | null = null, pipsN = 0, turn = 0
    for (const c of cards) {
      if (!c.card || c.card.is_land) continue
      const p = pips(c.card.mana_cost)[col] ?? 0
      if (!p) continue
      const t = Math.min(7, Math.max(1, Math.round(c.card.cmc ?? 1)))
      const n = needFor(Math.ceil(p), t)
      if (n > need) { need = n; card = c.card.name ?? c.name; pipsN = Math.ceil(p); turn = t }
    }
    return { color: col, sources: sources[col] ?? 0, rocks: rocks[col] ?? 0, need, card, pips: pipsN, turn }
  })
  const avgMv = nonland ? mvSum / nonland : 0
  const suggested = 31.42 + 3.13 * avgMv - 0.28 * cheap
  return { colors: perColor, lands, avgMv: Math.round(avgMv * 100) / 100, cheap, suggestedLands: Math.round(suggested), library: lib }
}
