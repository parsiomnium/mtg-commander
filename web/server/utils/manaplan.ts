import type { H3Event } from 'h3'
import type { DeckCard } from './analysis.ts'
import { probAtLeast } from './hypergeo.ts'

/**
 * Cambios de maná: si faltan tierras o fuentes de un color, propone CAMBIOS (no agregados) que no sacan
 * ninguna función de su rango. Tierras ordenadas por cómo entran: 1 enderezada · 2 condición fácil ·
 * 3 condición difícil · 4 siempre girada (al final). Primero copias libres y básicas, después Compras.
 */
const BASICS: Record<string, string> = { Plains: 'W', Island: 'U', Swamp: 'B', Mountain: 'R', Forest: 'G' }
const BASIC_TYPE: Record<string, string> = { W: 'Plains', U: 'Island', B: 'Swamp', R: 'Mountain', G: 'Forest' }
export const TIER_LABEL: Record<number, string> = { 1: 'Enderezada', 2: 'Condición fácil', 3: 'Condición difícil', 4: 'Siempre girada' }

interface Cand { name: string, oracleId: string | null, text: string | null, type: string | null, produced: string, identity: string,
  isLand: boolean, cmc: number, roles: string[], src: 'libre' | 'basica' | 'compra', clp: number | null, tier: number, why: string }

/** Nivel de una tierra según su texto. */
export function landTier(text: string | null | undefined, deckTypes: (t: string) => number, lib: number): { tier: number, why: string } {
  const t = (text ?? '').replace(/\n/g, ' ')
  if (!/enters( the battlefield)? tapped|it enters tapped/i.test(t)) return { tier: 1, why: 'Entra enderezada' }
  if (/unless you have two or more opponents/i.test(t)) return { tier: 1, why: 'Con 2+ oponentes entra enderezada' }
  if (/you may pay 2 life/i.test(t)) return { tier: 2, why: 'Enderezada pagando 2 vidas' }
  if (/unless you control two or more basic lands/i.test(t)) {
    const basics = ['Plains', 'Island', 'Swamp', 'Mountain', 'Forest'].reduce((a, b) => a + deckTypes(b), 0)
    return basics >= 10 ? { tier: 2, why: 'Enderezada con 2 básicas' } : { tier: 3, why: 'Pide 2 básicas y hay pocas' }
  }
  if (/unless you control two or more other lands/i.test(t)) return { tier: 2, why: 'Enderezada desde el turno 3' }
  if (/unless you control two or fewer other lands/i.test(t)) return { tier: 3, why: 'Girada desde el turno 4' }
  const chk = /unless you control an? (\w+)(?: or an? (\w+))?/i.exec(t)
  if (chk && /^(Plains|Island|Swamp|Mountain|Forest)$/.test(chk[1]!)) {
    const n = deckTypes(chk[1]!) + (chk[2] ? deckTypes(chk[2]) : 0)
    const p = probAtLeast(lib, n, 9, 1)
    return { tier: p >= 0.8 ? 2 : 3, why: `Enderezada el ${Math.round(p * 100)} % en turno 2` }
  }
  if (/you may reveal/i.test(t)) return { tier: 3, why: 'Enderezada si muestras una carta del tipo' }
  if (/unless/i.test(t)) return { tier: 3, why: 'Enderezada con condición' }
  return { tier: 4, why: 'Siempre entra girada' }
}

export async function manaPlan(event: H3Event, opts: {
  userId: number, slug: string, identity: string, cards: DeckCard[], mb: any,
  roles: { key: string, have: number, lo: number | null, hi: number | null }[], keeps: Set<string>,
  inclusion: Map<string, number>, clp: (usd: number | null | undefined) => number | null, profile?: any,
}) {
  const { cards, mb, identity } = opts
  const colors = [...'WUBRG'].filter(c => identity.includes(c))
  const inIdentity = (ci: string) => [...(ci ?? '')].every(c => identity.includes(c))
  const main = cards.filter(c => c.section === 'main')
  const inDeck = new Set(main.map(c => c.card?.name ?? c.name))
  const lib = mb.library ?? 99
  // Cuántas tierras del mazo tienen un tipo básico (para las check lands)
  const deckTypes = (ty: string) => main.reduce((a, c) => a + ((c.card?.type_line ?? (BASIC_TYPE[BASICS[c.name] ?? ''] ?? '')).includes(ty) || c.name === ty ? c.quantity : 0), 0)

  const have: Record<string, number> = Object.fromEntries(mb.colors.map((c: any) => [c.color, c.sources + c.rocks]))
  // Igual que la vista: si faltan más de 6, el problema es una carta exigente (se atrasa), no la base de maná
  const need: Record<string, number> = Object.fromEntries(mb.colors.map((c: any) => [c.color,
    c.need && c.need - (c.sources + c.rocks) <= 6 ? c.need : 0]))
  const origNeed: Record<string, number> = Object.fromEntries(mb.colors.map((c: any) => [c.color, c.need || 0]))
  const short = () => colors.filter(c => need[c]! > have[c]!)
  const startShort = Object.fromEntries(short().map(c => [c, need[c]! - have[c]!]))
  const landMin = (mb.suggestedLands ?? 0) - 1
  let lands = mb.lands as number
  const landDef = opts.profile?.few_lands ? 0 : Math.max(0, landMin - lands)
  // Motor de maná del comandante: si ya alcanzan las tierras, mostrar en qué gastar el maná que sobra
  const surplus = !!opts.profile?.mana?.on && lands >= (mb.suggestedLands ?? 0)
  if (!landDef && !Object.keys(startShort).length && !surplus) return null

  // Candidatas: copias libres (tierras y ramp barato que dan color) + tierras de EDHREC para comprar + básicas
  const cols = `c.name, c.oracle_id, c.oracle_text, c.type_line, c.produced_mana, c.color_identity, c.cmc, c.is_land,
    COALESCE(c.roles_override, c.roles) AS roles, p.usd`
  const [free, buy] = await Promise.all([
    all<any>(event, `SELECT ${cols} FROM inventory i JOIN cards c ON c.name = i.card_name LEFT JOIN prices p ON p.card_name = c.name
      WHERE i.user_id = ? AND i.free_qty > 0 AND c.produced_mana != '' AND c.legal_commander = 1 AND (c.is_land = 1 OR c.cmc <= 2)`, opts.userId),
    opts.slug ? all<any>(event, `SELECT ${cols} FROM edhrec_cards e JOIN cards c ON c.name = e.card_name LEFT JOIN prices p ON p.card_name = c.name
      WHERE e.slug = ? AND c.is_land = 1 AND c.produced_mana != '' ORDER BY e.inclusion DESC LIMIT 80`, opts.slug) : Promise.resolve([]),
  ])
  const pool = new Map<string, Cand>()
  const add = (r: any, src: Cand['src']) => {
    if (pool.has(r.name) || inDeck.has(r.name) || BASICS[r.name] || !inIdentity(r.color_identity)) return
    const isLand = !!r.is_land
    const t = isLand ? landTier(r.oracle_text, deckTypes, lib) : { tier: 1, why: 'Ramp por ramp' }
    pool.set(r.name, { name: r.name, oracleId: r.oracle_id, text: r.oracle_text, type: r.type_line, produced: r.produced_mana ?? '',
      identity: r.color_identity ?? '', isLand, cmc: r.cmc ?? 0, roles: parseJSON<string[]>(r.roles, []), src, clp: opts.clp(r.usd), ...t })
  }
  for (const r of free) add(r, 'libre')
  for (const r of buy) add(r, 'compra')
  for (const [n, c] of Object.entries(BASICS)) if (colors.includes(c)) pool.set(n, { name: n, oracleId: null, text: null, type: 'Basic Land — ' + n,
    produced: c, identity: '', isLand: true, cmc: 0, roles: [], src: 'basica', clp: null, tier: 1, why: 'Básica' })

  const deckInfo = (c: DeckCard) => ({ name: c.name, oracleId: c.card?.oracle_id ?? null, text: c.card?.oracle_text ?? null, type: c.card?.type_line ?? (BASICS[c.name] ? 'Basic Land — ' + c.name : null) })
  const produces = (p: string) => colors.filter(c => p.includes(c))
  const used = new Set<string>()
  const score = (c: Cand) => {
    const sh = short()
    return [c.tier, -produces(c.produced).filter(x => sh.includes(x)).length, -produces(c.produced).length, c.src === 'compra' ? 1 : 0, c.clp ?? 0]
  }
  const cmp = (a: number[], b: number[]) => { for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i]! - b[i]!; return 0 }
  const bestIn = (filter: (c: Cand) => boolean) => [...pool.values()].filter(c => filter(c) && (BASICS[c.name] || !used.has(c.name)))
    .sort((a, b) => cmp(score(a), score(b)))
  const swapOf = (inn: Cand, out: ReturnType<typeof deckInfo>, kind: string, needed: boolean, gains: string[]) => ({
    in: { name: inn.name, oracleId: inn.oracleId, text: inn.text, type: inn.type, tier: inn.isLand ? inn.tier : null,
      tierLabel: inn.isLand ? TIER_LABEL[inn.tier] : 'Ramp', why: inn.why, src: inn.src, clp: inn.clp },
    out, kind, needed, gains,
  })
  const apply = (inn: Cand, outProduced: string) => {
    for (const c of produces(inn.produced)) have[c] = have[c]! + 1
    for (const c of produces(outProduced)) have[c] = have[c]! - 1
    if (!BASICS[inn.name]) used.add(inn.name)
  }
  const groups: any[] = []

  // A · Faltan tierras: entra una tierra, sale un hechizo de una función sobre el rango
  if (landDef) {
    const rc = new Map(opts.roles.map(r => [r.key, { ...r }]))
    const swaps: any[] = []
    const spells = main.filter(c => c.card && !c.card.is_land && !opts.keeps.has(c.name))
      .sort((a, b) => (opts.inclusion.get(a.card!.name) ?? 10) - (opts.inclusion.get(b.card!.name) ?? 10))
    for (let i = 0; i < landDef; i++) {
      const out = spells.find((c) => {
        const roles = cardRoles(c.card)
        if (!roles.length) return false
        return roles.every(r => { const x = rc.get(r); return !x || x.lo == null || x.have - 1 >= x.lo })
          && roles.some(r => { const x = rc.get(r); return x && x.hi != null && x.have > x.hi })
      })
      const inn = bestIn(c => c.isLand)[0]
      if (!out || !inn) break
      spells.splice(spells.indexOf(out), 1)
      for (const r of cardRoles(out.card)) rc.get(r)!.have--
      const surplus = cardRoles(out.card).filter(r => { const x = rc.get(r); return x && x.hi != null && x.have >= x.hi })
      apply(inn, out.card?.produced_mana ?? '')
      lands++
      swaps.push({ ...swapOf(inn, { ...deckInfo(out), note: surplus.map(r => `${ROLE_LABELS[r]} ${rc.get(r)!.have + 1} → ${rc.get(r)!.have}`).join(' · ') }, 'hechizo', true,
        ['T', ...produces(inn.produced)]) })
    }
    groups.push({ kind: 'tierras', title: `Faltan ${landDef} tierra${landDef > 1 ? 's' : ''}`,
      info: 'Para sumar tierras sale un hechizo de una función sobre el rango, nunca uno marcado «elegida a propósito».',
      empty: swaps.length ? null : 'Ninguna función está sobre el rango: hay que elegir a mano qué hechizo sacar.', swaps })
  }

  // B · Faltan fuentes de un color: tierra por tierra (y ramp por ramp con copias libres)
  if (Object.keys(startShort).length) {
    const swaps: any[] = []
    const deckLands = main.filter(c => c.card?.is_land || BASICS[c.name]).map(c => ({ c, produced: c.card?.produced_mana ?? BASICS[c.name] ?? '',
      tier: c.card ? landTier(c.card.oracle_text, deckTypes, lib).tier : 1, left: c.quantity }))
    const pickOut = () => {
      const sh = short()
      return deckLands.filter(l => l.left > 0 && !produces(l.produced).some(c => sh.includes(c))
        && produces(l.produced).every(c => have[c]! - 1 >= Math.max(need[c]!, origNeed[c]!)))
        // Sale primero lo siempre girado, después básicas del color que sobra; tierras útiles sin color, al final
        .sort((a, b) => (b.tier === 4 ? 1 : 0) - (a.tier === 4 ? 1 : 0)
          || (BASICS[b.c.name] ? 1 : 0) - (BASICS[a.c.name] ? 1 : 0)
          || (produces(b.produced).length ? 1 : 0) - (produces(a.produced).length ? 1 : 0)
          || Math.max(...produces(b.produced).map(c => have[c]! - need[c]!), 0) - Math.max(...produces(a.produced).map(c => have[c]! - need[c]!), 0)
          || b.tier - a.tier)[0]
    }
    for (let i = 0; i < 8 && swaps.length < 6; i++) {
      const needed = short().length > 0
      if (!needed && swaps.length >= 3) break
      const sh = needed ? short() : Object.keys(startShort)
      const inn = bestIn(c => c.isLand && produces(c.produced).some(x => sh.includes(x)) && !(!needed && BASICS[c.name]))[0]
      const out = pickOut()
      if (!inn || !out) break
      out.left--
      if (needed) apply(inn, out.produced); else used.add(inn.name)
      swaps.push(swapOf(inn, deckInfo(out.c), 'tierra', needed, produces(inn.produced).filter(c => !produces(out.produced).includes(c))))
    }
    // Ramp por ramp: una copia libre barata que da el color, por un ramp barato del mazo que no lo da
    const sh0 = Object.keys(startShort)
    const rock = bestIn(c => !c.isLand && c.src === 'libre' && c.roles.includes('ramp') && produces(c.produced).some(x => sh0.includes(x)))[0]
    const rockOut = main.find(c => c.card && !c.card.is_land && (c.card.cmc ?? 9) <= 2 && cardRoles(c.card).includes('ramp')
      && !opts.keeps.has(c.name) && !produces(c.card.produced_mana ?? '').some(x => sh0.includes(x)))
    if (rock && rockOut) {
      const needed = short().length > 0
      if (needed) apply(rock, rockOut.card?.produced_mana ?? '')
      swaps.push(swapOf(rock, deckInfo(rockOut), 'ramp', needed, produces(rock.produced).filter(c => !produces(rockOut.card?.produced_mana ?? '').includes(c))))
    }
    // Lo siempre girado al final
    swaps.sort((a, b) => (a.in.tier === 4 ? 1 : 0) - (b.in.tier === 4 ? 1 : 0))
    const NAME: Record<string, string> = { W: 'blancas', U: 'azules', B: 'negras', R: 'rojas', G: 'verdes' }
    const parts = Object.entries(startShort).map(([c, n]) => `${n} ${NAME[c]}`)
    groups.push({ kind: 'colores', title: `Faltan fuentes: ${parts.join(' · ')}`,
      info: 'Cambios tierra por tierra (o ramp por ramp): las funciones no se mueven. Primero las que entran enderezadas.', swaps })
  }

  if (surplus) {
    const sinkRows = await all<any>(event, `SELECT c.name, c.oracle_id, c.oracle_text, c.type_line, c.color_identity, c.mana_cost, e.inclusion,
        (SELECT COALESCE(SUM(free_qty), 0) FROM inventory WHERE user_id = ? AND card_name = c.name) AS free
      FROM edhrec_cards e JOIN cards c ON c.name = e.card_name
      WHERE e.slug = ? AND c.is_land = 0 AND (c.mana_cost LIKE '%{X}%' OR c.oracle_text LIKE '%{X}:%' OR c.oracle_text LIKE '%{X}, {T}%')
      ORDER BY e.inclusion DESC LIMIT 40`, opts.userId, opts.slug)
    const sinks = sinkRows.filter(r => !inDeck.has(r.name) && inIdentity(r.color_identity))
      .sort((a, b) => (b.free > 0 ? 1 : 0) - (a.free > 0 ? 1 : 0) || b.inclusion - a.inclusion).slice(0, 5)
      .map(r => ({ name: r.name, oracleId: r.oracle_id, text: r.oracle_text, type: r.type_line, free: r.free, inclusion: r.inclusion }))
    if (sinks.length) groups.push({ kind: 'gasto', title: 'Sobra maná: en qué gastarlo',
      info: `El motor del mazo (${opts.profile.mana.label}) da maná extra y el mazo ya tiene las tierras que necesita. En vez de más tierras, cartas con X de las más jugadas con este comandante; primero las copias libres.`,
      swaps: [], sinks })
  }
  return { groups, after: { colors: Object.fromEntries(colors.map(c => [c, have[c]])), lands } }
}
