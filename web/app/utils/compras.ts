// Filtros y agrupación de la lista de compras (todo en el navegador: la lista es corta).
export const TYPE_WORDS: Record<string, string> = {
  criatura: 'Creature', instantaneo: 'Instant', conjuro: 'Sorcery', artefacto: 'Artifact',
  encantamiento: 'Enchantment', planeswalker: 'Planeswalker', tierra: 'Land', batalla: 'Battle',
}
export const TYPE_LABEL: Record<string, string> = {
  criatura: 'Criatura', instantaneo: 'Instantáneo', conjuro: 'Conjuro', artefacto: 'Artefacto',
  encantamiento: 'Encantamiento', planeswalker: 'Planeswalker', tierra: 'Tierra', batalla: 'Batalla',
}
export const COLOR_NAME: Record<string, string> = { W: 'Blanco', U: 'Azul', B: 'Negro', R: 'Rojo', G: 'Verde', C: 'Incoloro' }

export interface ShopItem { name: string, type: string, colors: string, deckId: number | null, deck: string | null, clp: number | null, status: string }
export interface ShopFilter { color: string[], type: string[], deck: number | null, q: string }

const norm = (s: string) => s.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()

/** Tipos (claves de TYPE_WORDS) que tiene una carta; «Artifact Creature» es artefacto y criatura. */
export function typeKeys(typeLine: string): string[] {
  const front = (typeLine || '').split('//')[0]
  return Object.keys(TYPE_WORDS).filter(k => new RegExp(`\\b${TYPE_WORDS[k]}\\b`).test(front))
}

/** Color: basta con tener uno de los elegidos; «C» = incolora. Sin elegir, pasa todo. */
export function matchColor(colors: string, sel: string[]): boolean {
  if (!sel.length) return true
  return sel.some(c => (c === 'C' ? !colors : colors.includes(c)))
}

export function matchItem(i: ShopItem, f: ShopFilter): boolean {
  if (!matchColor(i.colors ?? '', f.color)) return false
  if (f.type.length) { const t = typeKeys(i.type); if (!f.type.some(k => t.includes(k))) return false }
  if (f.deck != null && i.deckId !== f.deck) return false
  if (f.q && !norm(i.name).includes(norm(f.q))) return false
  return true
}

export interface ShopGroup<T> { key: string, deckId: number | null, title: string, falta: number, rows: T[] }

/** Agrupa por mazo (el de más plata primero); «Sin mazo» al final. Con grouped = false, una sola lista por precio. */
export function groupItems<T extends ShopItem>(items: T[], grouped: boolean): ShopGroup<T>[] {
  const byPrice = (a: T, b: T) => (b.clp ?? 0) - (a.clp ?? 0) || a.name.localeCompare(b.name)
  if (!items.length) return []
  const falta = (rows: T[]) => rows.filter(r => r.status === 'pendiente').reduce((a, r) => a + (r.clp ?? 0), 0)
  if (!grouped) { const rows = items.slice().sort(byPrice); return [{ key: 'todas', deckId: null, title: '', falta: falta(rows), rows }] }
  const map = new Map<string, T[]>()
  for (const i of items) { const k = i.deckId == null ? 'sin' : String(i.deckId); map.set(k, [...(map.get(k) ?? []), i]) }
  const groups = [...map.entries()].map(([key, rows]) => {
    rows.sort(byPrice)
    return { key, deckId: rows[0]!.deckId, title: rows[0]!.deck ? rows[0]!.deck.split(',')[0]! : 'Sin mazo', falta: falta(rows), rows, total: rows.reduce((a, r) => a + (r.clp ?? 0), 0) }
  })
  groups.sort((a, b) => (a.key === 'sin' ? 1 : 0) - (b.key === 'sin' ? 1 : 0) || b.total - a.total || a.title.localeCompare(b.title))
  return groups.map(({ total: _t, ...g }) => g)
}
