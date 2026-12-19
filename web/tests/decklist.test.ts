// Ejecutar con: node --test tests/  (Node 22+ quita los tipos de TypeScript solo)
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { parseDecklist, normalizeName, diffCards, slugify } from '../server/utils/decklist.ts'
import { computeCurve, computeColors, computeRoles, computeManaBase, roleRanges, pips } from '../server/utils/analysis.ts'
import { probAtLeast } from '../server/utils/hypergeo.ts'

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

test('probabilidades exactas (hipergeométrica)', () => {
  // Una sola copia en 99 cartas: 7/99 en la mano inicial
  assert.ok(Math.abs(probAtLeast(99, 1, 7) - 7 / 99) < 1e-9)
  assert.equal(probAtLeast(99, 0, 7), 0)
  assert.equal(probAtLeast(99, 99, 7, 7), 1)
  // 36 tierras: al menos 3 en la mano inicial ~ 0.48
  const p = probAtLeast(99, 36, 7, 3)
  assert.ok(p > 0.45 && p < 0.52, String(p))
})

test('rangos, robo/ramp separados y base de maná', () => {
  const card = (o: Partial<any>) => ({ name: 'x', mana_cost: '', cmc: 0, type_line: '', color_identity: '', produced_mana: '', is_land: 0, game_changer: 0, roles: '[]', roles_override: null, ...o })
  const cards = [
    { name: 'Kwia', quantity: 1, section: 'commander', card: card({ name: 'Kwia', mana_cost: '{2}{G}{W}', cmc: 4 }) },
    { name: 'Rampant Growth', quantity: 1, section: 'main', card: card({ name: 'Rampant Growth', mana_cost: '{1}{G}', cmc: 2, type_line: 'Sorcery', roles: '["ramp"]' }) },
    { name: 'Cultivate', quantity: 1, section: 'main', card: card({ name: 'Cultivate', mana_cost: '{2}{G}', cmc: 3, type_line: 'Sorcery', roles: '["ramp"]' }) },
    { name: 'Phyrexian Arena', quantity: 1, section: 'main', card: card({ name: 'Phyrexian Arena', mana_cost: '{1}{W}{W}', cmc: 3, type_line: 'Enchantment', roles: '["robo"]' }) },
    { name: 'Forest', quantity: 20, section: 'main', card: null },
    { name: 'Plains', quantity: 10, section: 'main', card: null },
  ]
  const ranges = roleRanges({ ramp: 10, robo: 9 }, [{ ramp: 14, robo: 7 }, { ramp: 12, robo: 11 }])
  assert.deepEqual([ranges.ramp!.lo, ranges.ramp!.hi, ranges.robo!.lo, ranges.robo!.hi], [10, 14, 7, 11])
  const roles = computeRoles(cards.filter(c => c.section === 'main'), { ramp: 10 }, ranges)
  const ramp = roles.find(r => r.key === 'ramp')!
  assert.deepEqual([ramp.split!.a, ramp.split!.b, ramp.lo, ramp.hi], [1, 1, 10, 14])
  assert.equal(roles.find(r => r.key === 'robo')!.split!.a, 1) // encantamiento = motor
  const mb = computeManaBase(cards, 'WG', { target: 0.9, mulligans: 0 })
  assert.equal(mb.lands, 30)
  const w = mb.colors.find(c => c.color === 'W')!
  assert.equal(w.sources, 10)
  assert.equal(w.card, 'Phyrexian Arena')
  assert.ok(Math.abs(w.onTime! - probAtLeast(33, 10, 10, 2)) < 1e-9)
  // «need» = mínimo de fuentes para el 90 %
  assert.ok(probAtLeast(33, w.need, 10, 2) >= 0.9 && probAtLeast(33, w.need - 1, 10, 2) < 0.9)
  // Con mulligans la probabilidad sube y la meta de 75 % pide menos fuentes
  const mb2 = computeManaBase(cards, 'WG')
  const w2 = mb2.colors.find((c: any) => c.color === w.color)
  assert.ok(w2.onTime > w.onTime && w2.need <= w.need)
})
