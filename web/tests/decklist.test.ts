// Ejecutar con: node --test tests/  (Node 22+ quita los tipos de TypeScript solo)
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { parseDecklist, normalizeName, diffCards, slugify } from '../server/utils/decklist.ts'
import { computeCurve, computeColors, computeRoles, pips } from '../server/utils/analysis.ts'

const deckFile = (f: string) => readFileSync(new URL(`../../data/decks/${f}`, import.meta.url), 'utf8')

test('lee las exportaciones reales de Moxfield', () => {
  const cases: [string, string, number, number][] = [
    ['kwia-vigorbloom.txt', 'Kwia Vigorbloom', 100, 0],
    ['lathril-blade-of-the-elves.txt', 'Lathril, Blade of the Elves', 100, 0],
    ['oloro-ageless-ascetic.txt', 'Oloro, Ageless Ascetic', 100, 0],
    ['sidisi-brood-tyrant.txt', 'Sidisi, Brood Tyrant', 82, 0],
    ['the-scarab-god.txt', 'The Scarab God', 100, 6],
  ]
  for (const [f, cmd, total, ignored] of cases) {
    const d = parseDecklist(deckFile(f))
    assert.deepEqual(d.commanders, [cmd], f)
    assert.equal(d.total, total, f)
    assert.equal(Object.values(d.ignored).reduce((a, b) => a + b, 0), ignored, f)
  }
})

test('nombres, encabezados y diferencias', () => {
  assert.equal(normalizeName('Never/Return'), 'Never // Return')
  assert.equal(normalizeName('Sol Ring (C21) 263 *F*'), 'Sol Ring')
  const d = parseDecklist('Commander\n1 Kwia Vigorbloom\n\nDeck\n1 Sol Ring\n10 Forest\n')
  assert.deepEqual(d.commanders, ['Kwia Vigorbloom'])
  assert.deepEqual(d.main, { 'Sol Ring': 1, Forest: 10 })
  const r = diffCards({ A: 1, B: 1, Forest: 10 }, { A: 1, C: 1, Forest: 9 })
  assert.deepEqual(r.added, { C: 1 })
  assert.deepEqual(r.removed, { B: 1, Forest: 1 })
  assert.equal(slugify('Lathril, Blade of the Elves'), 'lathril-blade-of-the-elves')
  assert.equal(slugify('Haldir, Lórien Lieutenant'), 'haldir-lorien-lieutenant')
})

test('curva, colores y funciones', () => {
  const card = (o: Partial<any>) => ({ name: 'x', mana_cost: '', cmc: 0, type_line: '', color_identity: '', produced_mana: '', is_land: 0, game_changer: 0, roles: '[]', roles_override: null, ...o })
  const cards = [
    { name: 'Cultivate', quantity: 1, section: 'main', card: card({ mana_cost: '{2}{G}', cmc: 3, roles: '["ramp"]' }) },
    { name: 'Swords', quantity: 1, section: 'main', card: card({ mana_cost: '{W}', cmc: 1, roles: '["removal"]' }) },
    { name: 'Forest', quantity: 3, section: 'main', card: card({ is_land: 1, produced_mana: 'G' }) },
    { name: 'Plains', quantity: 1, section: 'main', card: card({ is_land: 1, produced_mana: 'W' }) },
  ]
  const curve = computeCurve(cards)
  assert.equal(curve.spells, 2)
  assert.equal(curve.lands, 4)
  assert.equal(curve.avg, 2)
  const colors = computeColors(cards, 'WG')
  assert.deepEqual(colors.map(c => [c.color, c.sourcesPct, c.symbolsPct]), [['W', 25, 50], ['G', 75, 50]])
  const roles = computeRoles(cards, { ramp: 3 })
  assert.equal(roles.find(r => r.key === 'ramp')!.deficit, true)
  assert.deepEqual(pips('{2}{G}{G/W}'), { G: 1.5, W: 0.5 })
})
