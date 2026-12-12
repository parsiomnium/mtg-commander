// Lectura de listas de Moxfield. Misma lógica que job/mtgjob/decklist.py (probada con los mismos casos).

const LINE = /^\s*(\d+)\s*x?\s+(.+?)\s*$/i
const SET_SUFFIX = /\s+\([A-Za-z0-9]{2,6}\)\s+\S+(\s+\*[A-Z]\*)*\s*$/
const MARKERS = /(\s+\*[A-Z]\*)+\s*$/
const IGNORED = new Set(['sideboard', 'maybeboard', 'considering', 'tokens', 'token'])
const COMMANDER = new Set(['commander', 'commanders'])
const MAIN = new Set(['deck', 'main', 'mainboard', 'companion'])

export const BASIC_LANDS = new Set([
  'Plains', 'Island', 'Swamp', 'Mountain', 'Forest', 'Wastes',
  'Snow-Covered Plains', 'Snow-Covered Island', 'Snow-Covered Swamp', 'Snow-Covered Mountain', 'Snow-Covered Forest',
])

export interface ParsedDeck {
  commanders: string[]
  main: Record<string, number>
  ignored: Record<string, number>
  unparsed: string[]
  total: number
}

export function normalizeName(name: string): string {
  let n = name.replace(SET_SUFFIX, '').replace(MARKERS, '').trim()
  // «Fire/Ice» → «Fire // Ice». Un «//» pegado es parte del nombre real (SP//dr, Piloted by Peni) y no se toca.
  if (!n.includes('//') && /^[^/]+\/[^/]+$/.test(n)) n = n.split('/').map(p => p.trim()).join(' // ')
  return n
}

function header(line: string): string | null {
  const t = line.trim()
  const word = t.replace(/:$/, '').trim().toLowerCase()
  if (t.endsWith(':') || IGNORED.has(word) || COMMANDER.has(word) || MAIN.has(word)) return word
  return null
}

export function parseDecklist(text: string): ParsedDeck {
  type Block = { section: string, cards: [number, string][] }
  const blocks: Block[] = []
  let section = 'main'
  let current: [number, string][] = []
  const unparsed: string[] = []
  const flush = () => {
    if (current.length) blocks.push({ section, cards: current })
    current = []
  }
  for (const raw of text.replace(/\r\n/g, '\n').split('\n')) {
    const line = raw.trim()
    if (!line || line.startsWith('//') || line.startsWith('#')) {
      flush()
      if (!line && IGNORED.has(section)) section = 'after-ignored'
      continue
    }
    const head = header(line)
    if (head !== null && !LINE.test(line)) {
      flush()
      section = IGNORED.has(head) ? head : COMMANDER.has(head) ? 'commander' : 'main'
      continue
    }
    const m = LINE.exec(line)
    if (!m) { unparsed.push(line); continue }
    current.push([Number(m[1]), normalizeName(m[2]!)])
  }
  flush()

  const explicit = blocks.some(b => b.section === 'commander')
  const mainBlocks = blocks.filter(b => !IGNORED.has(b.section)).map(b => ({ ...b }))
  if (!explicit) {
    const idx = mainBlocks.map((b, i) => (b.section === 'main' || b.section === 'after-ignored') ? i : -1).filter(i => i >= 0)
    if (idx.length >= 2) {
      const last = mainBlocks[idx[idx.length - 1]!]!
      if (last.cards.length >= 1 && last.cards.length <= 2 && last.cards.every(([q]) => q === 1)) last.section = 'commander'
    }
  }
  const deck: ParsedDeck = { commanders: [], main: {}, ignored: {}, unparsed, total: 0 }
  for (const b of blocks) {
    if (!IGNORED.has(b.section)) continue
    for (const [q, n] of b.cards) deck.ignored[n] = (deck.ignored[n] ?? 0) + q
  }
  for (const b of mainBlocks) {
    for (const [q, n] of b.cards) {
      if (b.section === 'commander') deck.commanders.push(n)
      else deck.main[n] = (deck.main[n] ?? 0) + q
    }
  }
  deck.total = Object.values(deck.main).reduce((a, b) => a + b, 0) + deck.commanders.length
  return deck
}

export function allCards(deck: Pick<ParsedDeck, 'commanders' | 'main'>): Record<string, number> {
  const out = { ...deck.main }
  for (const c of deck.commanders) out[c] = (out[c] ?? 0) + 1
  return out
}

export function diffCards(oldCards: Record<string, number>, newCards: Record<string, number>) {
  const added: Record<string, number> = {}
  const removed: Record<string, number> = {}
  for (const name of new Set([...Object.keys(oldCards), ...Object.keys(newCards)])) {
    const d = (newCards[name] ?? 0) - (oldCards[name] ?? 0)
    if (d > 0) added[name] = d
    else if (d < 0) removed[name] = -d
  }
  return { added, removed }
}

export function slugify(name: string): string {
  return name.split(' // ')[0]!
    .normalize('NFKD').replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/[’'`,.!?:"()]/g, '')
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
}
