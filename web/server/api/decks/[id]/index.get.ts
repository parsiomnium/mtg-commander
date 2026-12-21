// Todo lo de un mazo: cartas, análisis, bracket, EDHREC, combos, historial y bitácora.
export default defineEventHandler(async (event) => {
  const id = Number(getRouterParam(event, 'id'))
  const deck = await first<any>(event, 'SELECT * FROM decks WHERE id = ?', id)
  if (!deck) throw createError({ statusCode: 404, statusMessage: 'Mazo no encontrado' })
  const commanders = parseJSON<string[]>(deck.commanders, [])
  const ownerRow = await first<any>(event, 'SELECT slug, name FROM users WHERE id = ?', deck.user_id)
  const slug = commanders[0] ? slugify(commanders[0]) : ''
  const [cards, fx, bracketRow, edh, combos, versions, changes, journal, insightRows, themeList, chosen, games, saltRows, keepRows] = await Promise.all([
    deckCards(event, id),
    latestFx(event),
    first<any>(event, 'SELECT * FROM bracket WHERE deck_id = ?', id),
    first<any>(event, 'SELECT * FROM edhrec_commander WHERE slug = ?', slug),
    all<any>(event, 'SELECT * FROM combos WHERE deck_id = ? ORDER BY kind DESC', id),
    all<any>(event, 'SELECT id, note, created_at FROM deck_versions WHERE deck_id = ? ORDER BY id DESC', id),
    all<any>(event, `SELECT ch.*, (SELECT c.oracle_id FROM cards c WHERE c.name = ch.card_name) AS oracle_id
      FROM changes ch WHERE ch.deck_id = ? ORDER BY ch.id DESC`, id),
    all<any>(event, 'SELECT * FROM journal WHERE deck_id = ? ORDER BY id DESC', id),
    all<any>(event, 'SELECT kind, data, computed_at FROM deck_insights WHERE deck_id = ?', id),
    all<any>(event, 'SELECT theme, name, num_decks, fetched_at, role_avgs FROM edhrec_themes WHERE slug = ? ORDER BY num_decks DESC', slug),
    all<any>(event, 'SELECT theme FROM deck_themes WHERE deck_id = ?', id),
    all<any>(event, 'SELECT * FROM games WHERE deck_id = ? ORDER BY played_on DESC, id DESC', id),
    all<any>(event, `SELECT s.card_name, s.salt FROM card_salt s JOIN decks d ON d.id = ?
      JOIN deck_cards dc ON dc.version_id = d.current_version_id AND dc.name = s.card_name ORDER BY s.salt DESC`, id),
    all<{ card_name: string, reason: string | null }>(event, 'SELECT card_name, reason FROM deck_keeps WHERE deck_id = ?', id),
  ])
  const insights = Object.fromEntries(insightRows.map(r => [r.kind, parseJSON<any>(r.data, null)]))
  const rawRoleAvgs = parseJSON<Record<string, number>>(edh?.role_avgs, {})
  let roleAvgs = rawRoleAvgs
  const inDeck = new Set(cards.map(c => c.card?.name ?? c.name))
  const edhCards = slug ? await all<any>(event, `
    SELECT e.card_name, e.inclusion, e.synergy, e.num_decks, e.potential_decks, p.usd, p.source
    FROM edhrec_cards e LEFT JOIN prices p ON p.card_name = e.card_name
    WHERE e.slug = ? ORDER BY e.inclusion DESC`, slug) : []
  const byName = new Map(edhCards.map(e => [e.card_name, e]))
  // Imagen y texto para las cartas que muestran las listas de EDHREC, recortes y plan de bracket.
  const planNames: string[] = []
  const plan = insights.bracket_plan
  if (plan) for (const t of Object.values<any>(plan.targets ?? {})) {
    for (const list of Object.values<any>(t.add ?? {})) planNames.push(...list.map((c: any) => c.name))
    for (const list of Object.values<any>(t.remove ?? {})) planNames.push(...list.filter((n: any) => typeof n === 'string' && !n.includes(' + ')))
  }
  const cutNames = (insights.cuts?.candidates ?? []).map((c: any) => c.name)
  const info = await cardsByName(event, [...edhCards.slice(0, 30).map(e => e.card_name), ...planNames, ...cutNames])
  const withInfo = <T extends { name: string }>(o: T) => ({ ...o, oracleId: info.get(o.name)?.oracle_id ?? null, text: info.get(o.name)?.oracle_text ?? null, type: info.get(o.name)?.type_line ?? null })
  const clp = (usd: number | null | undefined) => (usd && fx ? Math.round(usd * fx.clp_per_usd) : null)

  const mainCards = cards.filter(c => c.section === 'main')
  const total = cards.reduce((a, c) => a + c.quantity, 0)
  const usd = cards.reduce((a, c) => a + ((c.card as any)?.usd ?? 0) * c.quantity, 0)
  const nonBasic = mainCards.filter(c => !BASIC_LANDS.has(c.name))
  // Perfil de estrategia (motores del comandante): ajusta rangos, funciones y tierras recomendadas
  const profile = readProfile(deck.profile, cards.filter(c => c.section === 'commander').map(c => (c.card as any)?.oracle_text))
  // Comandante de precon: EDHREC incluye mazos que son el precon casi igual; se saca esa parte del promedio
  let themeAvgs = themeList.map(t => parseJSON<Record<string, number> | null>(t.role_avgs, null)).filter((x): x is Record<string, number> => !!x)
  let preconAdj: any = null
  {
    const cmd = commanders[0] ?? ''
    const pl = deck.precon
      ? await first<any>(event, 'SELECT p.file_name, p.cards, i.name FROM precon_lists p LEFT JOIN precon_index i ON i.file_name = p.file_name WHERE p.file_name = ?', deck.precon)
      : cmd ? await first<any>(event, `SELECT p.file_name, p.cards, i.name FROM precon_lists p LEFT JOIN precon_index i ON i.file_name = p.file_name
          WHERE p.commanders LIKE ? ORDER BY i.release_date DESC LIMIT 1`, `%${JSON.stringify(cmd.split(' // ')[0]).slice(1, -1)}%`) : null
    if (pl && Object.keys(rawRoleAvgs).length) {
      const pc = parseJSON<Record<string, number>>(pl.cards, {})
      const names = Object.keys(pc)
      const info: any[] = []
      for (let i = 0; i < names.length; i += 90) {
        const part = names.slice(i, i + 90)
        info.push(...await all<any>(event, `SELECT name, is_land, COALESCE(roles_override, roles) AS roles FROM cards WHERE name IN (${part.map(() => '?').join(',')})`, ...part))
      }
      const incl = new Map(edhCards.map(e => [e.card_name, e.inclusion]))
      const nonland = info.filter(c => !c.is_land)
      const share = preconShare(nonland.map(c => incl.get(c.name) ?? 0))
      if (share) {
        const counts: Record<string, number> = {}
        for (const c of info) for (const r of parseJSON<string[]>(c.roles, [])) counts[r] = (counts[r] ?? 0) + (pc[c.name] ?? 1)
        roleAvgs = preconCorrect(rawRoleAvgs, share, counts)
        themeAvgs = themeAvgs.map(t => preconCorrect(t, share, counts))
        preconAdj = { name: pl.name ?? pl.file_name, share: Math.round(share * 100), counts, raw: rawRoleAvgs }
      }
    }
  }
  const ranges = roleRanges(roleAvgs, themeAvgs)
  if (profile.draw.on && ranges.robo) ranges.robo = { ...ranges.robo, lo: Math.max(0, ranges.robo.lo - profile.draw.robo_less) }
  // Elección propia por función: «no lo juego» (mínimo 0) o un mínimo propio
  for (const [k, c] of Object.entries(profile.roles ?? {})) {
    const r = ranges[k] ?? { lo: 0, hi: 0, sources: 2 }
    ranges[k] = c.mode === 'none' ? { ...r, lo: 0, sources: Math.max(2, r.sources) } : { ...r, lo: c.n ?? r.lo, hi: Math.max(r.hi, c.n ?? 0), sources: Math.max(2, r.sources) }
  }
  const roles = computeRoles(mainCards, roleAvgs, ranges).map((r) => {
    if (r.key === 'ramp' && profile.mana.on) return { ...r, have: r.have + profile.mana.ramp_equiv, engine: { label: profile.mana.label, n: profile.mana.ramp_equiv } }
    if (r.key === 'robo' && profile.draw.on) return { ...r, engine: { label: `${profile.draw.label}: mínimo −${profile.draw.robo_less}`, n: 0 } }
    return r
  }).map(r => ({ ...r, choice: profile.roles?.[r.key] ?? null }))
  const manaBase: any = computeManaBase(cards, deck.color_identity, { target: profile.mana_target, mulligans: profile.mulligans })
  manaBase.formulaLands = manaBase.suggestedLands
  if (profile.mana.on) manaBase.suggestedLands -= profile.mana.lands_less
  manaBase.engine = profile.mana.on ? { label: profile.mana.label, lands_less: profile.mana.lands_less } : null
  manaBase.fewLands = profile.few_lands
  // Cambios de maná (tierras que faltan y fuentes de color), calculados al día con la lista actual
  const mana = await manaPlan(event, {
    userId: COL, slug, identity: deck.color_identity, cards, mb: manaBase, roles, profile,
    keeps: new Set(keepRows.map(k => k.card_name)),
    inclusion: new Map(edhCards.map(e => [e.card_name, e.inclusion])), clp,
  })

  // Precon: diferencias con la lista oficial (por nombre de la cara frontal, sin básicas)
  let precon: any = null
  if (deck.precon) {
    const idx = await first<any>(event, 'SELECT name, code, release_date FROM precon_index WHERE file_name = ?', deck.precon)
    const list = await first<any>(event, 'SELECT cards FROM precon_lists WHERE file_name = ?', deck.precon)
    const key = (n: string) => n.split(' // ')[0].toLowerCase()
    if (list) {
      const official = parseJSON<Record<string, number>>(list.cards, {})
      const mine = new Map(mainCards.map(c => [key(c.name), c]))
      const offKeys = new Set(Object.keys(official).map(key))
      const missing = Object.keys(official).filter(n => !BASIC_LANDS.has(n) && !mine.has(key(n)))
      const added = mainCards.filter(c => !BASIC_LANDS.has(c.name) && !offKeys.has(key(c.name))).map(c => c.name)
      const pinfo = await cardsByName(event, missing)
      precon = { file: deck.precon, name: idx?.name ?? deck.precon, code: idx?.code ?? null, ready: true,
        missing: missing.map(n => ({ name: n, oracleId: pinfo.get(n)?.oracle_id ?? null })), added,
        same: Object.keys(official).filter(n => !BASIC_LANDS.has(n)).length - missing.length }
    } else {
      precon = { file: deck.precon, name: idx?.name ?? deck.precon, code: idx?.code ?? null, ready: false, missing: [], added: [], same: 0 }
    }
  }

  // Sin precon marcado: precons oficiales con el mismo comandante (para marcarlo con un toque)
  // Plan del mazo: guardado o propuesta automática (mecánicas clave + texto del comandante)
  const mechs = (await all<{ mechanic: string }>(event, 'SELECT mechanic FROM deck_mechanics WHERE deck_id = ?', deck.id)).map(r => r.mechanic)
  const savedPlan = readPlan(deck.plan)
  const deckPlan = { saved: !!savedPlan, ...(savedPlan ?? draftPlan(cards.filter(c => c.section === 'commander').map(c => (c.card as any)?.oracle_text), mechs)), options: PLAN_OPTIONS }
  const preconGuess = deck.precon ? [] : (await all<any>(event, 'SELECT file_name, name, code FROM precon_index WHERE commanders LIKE ? ORDER BY release_date DESC LIMIT 4',
    `%${JSON.stringify(commanders[0] ?? '').slice(1, -1)}%`)).map(r => ({ file: r.file_name, name: r.name, code: r.code }))

  return {
    precon, preconGuess, plan: deckPlan,
    deck: {
      id: deck.id, slug: deck.slug, name: deck.name, commanders, userId: deck.user_id, owner: ownerRow ? { slug: ownerRow.slug, name: ownerRow.name } : null,
      canEdit: true, identity: deck.color_identity, tier: deck.tier, featured: !!deck.featured, precon: deck.precon ?? null,
      role: deck.role ?? 'donante', targetBracket: deck.target_bracket ?? null, maxUsd: deck.max_card_usd ?? null,
      overBudget: deck.max_card_usd ? cards.filter(c => ((c.card as any)?.usd ?? 0) > deck.max_card_usd).map(c => ({ name: c.name, usd: (c.card as any)?.usd })) : [],
      total, format: deck.format ?? 'commander', size: deck.format === 'standard' ? 60 : 100, building: total < (deck.format === 'standard' ? 60 : 100), updatedAt: deck.updated_at, bracketOverride: deck.bracket_override,
      usd: Math.round(usd * 100) / 100, clp: clp(usd),
      commanderOid: (cards.find(c => c.section === 'commander')?.card as any)?.oracle_id ?? null,
      strategyNote: deck.strategy_note ?? '',
    },
    // Estrategias de EDHREC para este comandante, con el parecido calculado por el job y las elegidas.
    themes: (() => {
      const match = new Map<string, any>((insights.themes ?? []).map((t: any) => [t.theme, t]))
      const mine = new Set(chosen.map(c => c.theme))
      return {
        chosen: [...mine].map(t => ({ theme: t, name: themeList.find(x => x.theme === t)?.name ?? t, ready: !!themeList.find(x => x.theme === t)?.fetched_at })),
        list: themeList.map(t => ({ theme: t.theme, name: t.name, numDecks: t.num_decks, chosen: mine.has(t.theme),
          match: match.get(t.theme)?.match ?? null, have: match.get(t.theme)?.have ?? null, key: match.get(t.theme)?.key ?? null,
          cards: match.get(t.theme)?.cards ?? [] })),
      }
    })(),
    fx,
    cards: cards.map(c => ({
      name: c.name, quantity: c.quantity, section: c.section,
      type: c.card?.type_line ?? null, cmc: c.card?.cmc ?? null, manaCost: c.card?.mana_cost ?? null,
      roles: cardRoles(c.card), rolesOverride: c.card?.roles_override != null, gameChanger: !!c.card?.game_changer,
      oracleId: (c.card as any)?.oracle_id ?? null, text: (c.card as any)?.oracle_text ?? null, usd: (c.card as any)?.usd ?? null, clp: clp((c.card as any)?.usd),
      priceSource: (c.card as any)?.price_source ?? null, missingData: !c.card,
      inclusion: byName.get(c.card?.name ?? c.name)?.inclusion ?? null,
      synergy: byName.get(c.card?.name ?? c.name)?.synergy ?? null,
    })),
    analysis: {
      curve: computeCurve(mainCards),
      colors: computeColors(cards, deck.color_identity),
      roles,
      manaBase,
      preconAdj,
    },
    manaPlan: mana,
    profile,
    salt: {
      total: Math.round(saltRows.reduce((a, r) => a + r.salt, 0) * 10) / 10,
      cards: saltRows.slice(0, 8).map(r => ({ name: r.card_name, salt: r.salt })),
      counted: saltRows.length,
    },
    games: (() => {
      const list = games.map(g => ({ ...g, cards: parseJSON<string[]>(g.cards, []), lacked: parseJSON<string[]>(g.lacked, []) }))
      const lacked: Record<string, number> = {}
      for (const g of list) for (const k of g.lacked) lacked[k] = (lacked[k] ?? 0) + 1
      const withFeedback = list.filter(g => g.feedback).length
      const won = list.filter(g => g.place === 1)
      const turns = won.map(g => g.turn).filter((t): t is number => !!t)
      const avgPlayers = list.length ? list.reduce((a, g) => a + g.players, 0) / list.length : 0
      return {
        list, played: list.length, won: won.length, lacked, withFeedback,
        winRate: list.length ? Math.round(won.length / list.length * 100) : null,
        expected: avgPlayers ? Math.round(100 / avgPlayers) : null,
        avgWinTurn: turns.length ? Math.round(turns.reduce((a, b) => a + b, 0) / turns.length * 10) / 10 : null,
      }
    })(),
    bracket: bracketRow ? { computed: bracketRow.computed, ...parseJSON<any>(bracketRow.criteria, {}), at: bracketRow.computed_at } : null,
    edhrec: edh ? {
      slug, numDecks: edh.num_decks, fetchedAt: edh.fetched_at, smallSample: edh.num_decks < 50,
      popularMissing: edhCards.filter(e => !inDeck.has(e.card_name)).slice(0, 15)
        .map(e => withInfo({ name: e.card_name, inclusion: e.inclusion, synergy: e.synergy, usd: e.usd, clp: clp(e.usd) })),
      leastPlayed: nonBasic.filter(c => !c.card?.is_land).map(c => ({
        name: c.name, inclusion: byName.get(c.card?.name ?? c.name)?.inclusion ?? 0, synergy: byName.get(c.card?.name ?? c.name)?.synergy ?? null,
        oracleId: c.card?.oracle_id ?? null, text: c.card?.oracle_text ?? null, type: c.card?.type_line ?? null,
      })).sort((a, b) => a.inclusion - b.inclusion).slice(0, 15),
    } : null,
    // «Tus elecciones propias»: análisis del job + marcas al día («la elegí a propósito»)
    picks: (() => {
      const keeps = new Map(keepRows.map(k => [k.card_name, k.reason]))
      const byCard = new Map(cards.map(c => [c.name, c]))
      const list = (insights.picks?.cards ?? []).filter((p: any) => byCard.has(p.name)).map((p: any) => {
        const c = byCard.get(p.name)!
        const kept = keeps.has(p.name)
        return { ...p, kept, keepReason: keeps.get(p.name) ?? null, verdict: kept ? 'propia' : (p.verdict === 'propia' ? (p.reasons.length ? 'justificada' : 'sin_razon') : p.verdict),
          oracleId: c.card?.oracle_id ?? null, text: c.card?.oracle_text ?? null, type: c.card?.type_line ?? null }
      })
      return { ready: !!insights.picks, low: insights.picks?.low ?? 10, themes: insights.picks?.themes ?? [], cards: list }
    })(),
    // Tierras básicas de arte completo (edición del comandante): nombre -> ruta de imagen local
    basics: Object.fromEntries(Object.entries<any>(insights.basics?.lands ?? {}).map(([n, v]) => {
      const m = /\/(front\/[0-9a-f]\/[0-9a-f]\/[0-9a-f-]{36}\.jpg)/.exec(v.image ?? '')
      return [n, m ? { img: `/img/p/normal/${m[1]}`, set: v.set, setName: v.set_name } : null]
    }).filter(([, v]) => v)),
    cuts: insights.cuts ? { ...insights.cuts, candidates: insights.cuts.candidates.map((c: any) => withInfo(c)) } : null,
    bracketPlan: plan ? {
      ...plan,
      targets: Object.fromEntries(Object.entries<any>(plan.targets).map(([k, t]) => [k, {
        ...t,
        add: Object.fromEntries(Object.entries<any>(t.add ?? {}).map(([kk, list]) => [kk, list.map((c: any) => ({ ...withInfo(c), clp: clp(c.usd) }))])),
        remove: Object.fromEntries(Object.entries<any>(t.remove ?? {}).map(([kk, list]) => [kk, list.map((n: string) => withInfo({ name: n }))])),
      }])),
    } : null,
    combos: combos.map(c => ({
      id: c.combo_id, kind: c.kind, cards: parseJSON<string[]>(c.cards, []), missing: parseJSON<string[]>(c.missing, []), produces: c.produces,
      steps: (c.description ?? '').split('\n').map((x: string) => x.trim()).filter(Boolean),
      prereq: (c.prereq ?? '').split('\n').map((x: string) => x.trim()).filter(Boolean),
      manaNeeded: c.mana_needed ?? '', uses: parseJSON<{ name: string, zones: string[] }[]>(c.uses, []),
      requires: parseJSON<string[]>(c.requires, []), popularity: c.popularity ?? null,
    })).sort((a, b) => (a.kind === b.kind ? (b.popularity ?? 0) - (a.popularity ?? 0) : a.kind === 'incluido' ? -1 : 1)),
    history: versions.map(v => ({ ...v, changes: changes.filter(ch => ch.version_id === v.id) })),
    journal: journal.map(j => ({ ...j, cards: parseJSON<string[]>(j.cards, []) })),
  }
})
