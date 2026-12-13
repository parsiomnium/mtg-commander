import { test } from 'node:test'
import assert from 'node:assert/strict'
import { typeKeys, matchColor, matchItem, groupItems, type ShopItem } from '../app/utils/compras.ts'

const mk = (name: string, type: string, colors: string, deckId: number | null, deck: string | null, clp: number, status = 'pendiente'): ShopItem =>
  ({ name, type, colors, deckId, deck, clp, status })
const ITEMS = [
  mk('Solphim, Mayhem Dominus', 'Legendary Creature — Phyrexian Horror', 'R', 9, 'Ingris Stingerquill, Poison Pact', 44241),
  mk('Contagion Engine', 'Artifact', '', 9, 'Ingris Stingerquill, Poison Pact', 18513),
  mk("Soul's Attendant", 'Creature — Human Cleric', 'W', 1, 'Kwia Vigorbloom, Lotus Guardian', 15426),
  mk('Luxury Suite', 'Land', 'BR', 9, 'Ingris Stingerquill, Poison Pact', 13368),
  mk('Glistening Oil', 'Enchantment — Aura', 'B', 9, 'Ingris Stingerquill, Poison Pact', 12339, 'comprada'),
  mk('Carta suelta', 'Artifact Creature — Golem', '', null, null, 500),
]
const F = { color: [] as string[], type: [] as string[], deck: null as number | null, q: '' }

test('tipos: una carta puede tener varios', () => {
  assert.deepEqual(typeKeys('Artifact Creature — Golem'), ['criatura', 'artefacto'])
  assert.deepEqual(typeKeys('Land'), ['tierra'])
  assert.deepEqual(typeKeys('Legendary Creature — Phyrexian Horror'), ['criatura'])
  assert.deepEqual(typeKeys('Instant // Sorcery'), ['instantaneo'])
  assert.deepEqual(typeKeys(''), [])
})

test('color: cualquiera de los elegidos; C es incolora', () => {
  assert.equal(matchColor('BR', ['R']), true)
  assert.equal(matchColor('BR', ['B']), true)
  assert.equal(matchColor('BR', ['W', 'G']), false)
  assert.equal(matchColor('', ['C']), true)
  assert.equal(matchColor('W', ['C']), false)
  assert.equal(matchColor('W', []), true)
})

test('filtros combinados', () => {
  const names = (f: Partial<typeof F>) => ITEMS.filter(i => matchItem(i, { ...F, ...f })).map(i => i.name)
  assert.equal(names({}).length, 6)
  assert.deepEqual(names({ color: ['R'], type: ['criatura'] }), ['Solphim, Mayhem Dominus'])
  assert.deepEqual(names({ type: ['artefacto'] }), ['Contagion Engine', 'Carta suelta'])
  assert.deepEqual(names({ deck: 1 }), ["Soul's Attendant"])
  assert.deepEqual(names({ q: 'soul' }), ["Soul's Attendant"])
  assert.deepEqual(names({ q: 'CONTAGIÓN' }), ['Contagion Engine'])
  assert.deepEqual(names({ q: 'zzz' }), [])
  assert.deepEqual(names({ color: ['C'], deck: 9 }), ['Contagion Engine'])
})

test('agrupa por mazo con lo que falta pagar', () => {
  const g = groupItems(ITEMS, true)
  assert.deepEqual(g.map(x => x.title), ['Ingris Stingerquill', 'Kwia Vigorbloom', 'Sin mazo'])
  assert.equal(g[0]!.falta, 44241 + 18513 + 13368)
  assert.equal(g[0]!.rows[0]!.name, 'Solphim, Mayhem Dominus')
  assert.equal(g[2]!.deckId, null)
})

test('sin agrupar: una lista por precio', () => {
  const g = groupItems(ITEMS, false)
  assert.equal(g.length, 1)
  assert.equal(g[0]!.rows[0]!.clp, 44241)
  assert.deepEqual(groupItems([], true), [])
})
