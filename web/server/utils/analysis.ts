// Análisis inmediato de un mazo con los datos de cartas ya guardados en D1.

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

export function computeRoles(cards: DeckCard[], averages: Record<string, number>) {
  const have: Record<string, number> = Object.fromEntries(ROLE_KEYS.map(k => [k, 0]))
  const members: Record<string, string[]> = Object.fromEntries(ROLE_KEYS.map(k => [k, []]))
  for (const c of cards) {
    for (const r of cardRoles(c.card)) {
      have[r]! += c.quantity
      members[r]!.push(c.name)
    }
  }
  return ROLE_KEYS.map(k => ({
    key: k, label: ROLE_LABELS[k]!, have: have[k]!, avg: averages[k] ?? null,
    deficit: averages[k] ? have[k]! < averages[k]! : false, cards: members[k]!,
  }))
}
