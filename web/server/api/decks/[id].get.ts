// Todo lo de un mazo: cartas, análisis, bracket, EDHREC, combos, historial y bitácora.
export default defineEventHandler(async (event) => {
  const id = Number(getRouterParam(event, 'id'))
  const deck = await first<any>(event, 'SELECT * FROM decks WHERE id = ?', id)
  if (!deck) throw createError({ statusCode: 404, statusMessage: 'Mazo no encontrado' })
  const commanders = parseJSON<string[]>(deck.commanders, [])
  const slug = commanders[0] ? slugify(commanders[0]) : ''
  const [cards, fx, bracketRow, edh, combos, versions, changes, journal] = await Promise.all([
    deckCards(event, id),
    latestFx(event),
    first<any>(event, 'SELECT * FROM bracket WHERE deck_id = ?', id),
    first<any>(event, 'SELECT * FROM edhrec_commander WHERE slug = ?', slug),
    all<any>(event, 'SELECT * FROM combos WHERE deck_id = ? ORDER BY kind DESC', id),
    all<any>(event, 'SELECT id, note, created_at FROM deck_versions WHERE deck_id = ? ORDER BY id DESC', id),
    all<any>(event, 'SELECT * FROM changes WHERE deck_id = ? ORDER BY id DESC', id),
    all<any>(event, 'SELECT * FROM journal WHERE deck_id = ? ORDER BY id DESC', id),
  ])
  const roleAvgs = parseJSON<Record<string, number>>(edh?.role_avgs, {})
  const inDeck = new Set(cards.map(c => c.card?.name ?? c.name))
  const edhCards = slug ? await all<any>(event, `
    SELECT e.card_name, e.inclusion, e.synergy, e.num_decks, e.potential_decks, p.usd, p.source
    FROM edhrec_cards e LEFT JOIN prices p ON p.card_name = e.card_name
    WHERE e.slug = ? ORDER BY e.inclusion DESC`, slug) : []
  const byName = new Map(edhCards.map(e => [e.card_name, e]))
  const clp = (usd: number | null | undefined) => (usd && fx ? Math.round(usd * fx.clp_per_usd) : null)

  const mainCards = cards.filter(c => c.section === 'main')
  const total = cards.reduce((a, c) => a + c.quantity, 0)
  const usd = cards.reduce((a, c) => a + ((c.card as any)?.usd ?? 0) * c.quantity, 0)
  const nonBasic = mainCards.filter(c => !BASIC_LANDS.has(c.name))

  return {
    deck: {
      id: deck.id, slug: deck.slug, name: deck.name, commanders, identity: deck.color_identity, tier: deck.tier,
      total, building: total < 100, updatedAt: deck.updated_at, bracketOverride: deck.bracket_override,
      usd: Math.round(usd * 100) / 100, clp: clp(usd),
    },
    fx,
    cards: cards.map(c => ({
      name: c.name, quantity: c.quantity, section: c.section,
      type: c.card?.type_line ?? null, cmc: c.card?.cmc ?? null, manaCost: c.card?.mana_cost ?? null,
      roles: cardRoles(c.card), rolesOverride: c.card?.roles_override != null, gameChanger: !!c.card?.game_changer,
      image: (c.card as any)?.image_url ?? null, usd: (c.card as any)?.usd ?? null, clp: clp((c.card as any)?.usd),
      priceSource: (c.card as any)?.price_source ?? null, missingData: !c.card,
      inclusion: byName.get(c.card?.name ?? c.name)?.inclusion ?? null,
      synergy: byName.get(c.card?.name ?? c.name)?.synergy ?? null,
    })),
    analysis: {
      curve: computeCurve(mainCards),
      colors: computeColors(cards, deck.color_identity),
      roles: computeRoles(mainCards, roleAvgs),
    },
    bracket: bracketRow ? { computed: bracketRow.computed, ...parseJSON<any>(bracketRow.criteria, {}), at: bracketRow.computed_at } : null,
    edhrec: edh ? {
      slug, numDecks: edh.num_decks, fetchedAt: edh.fetched_at, smallSample: edh.num_decks < 50,
      popularMissing: edhCards.filter(e => !inDeck.has(e.card_name)).slice(0, 15)
        .map(e => ({ name: e.card_name, inclusion: e.inclusion, synergy: e.synergy, usd: e.usd, clp: clp(e.usd) })),
      leastPlayed: nonBasic.map(c => ({ name: c.name, inclusion: byName.get(c.card?.name ?? c.name)?.inclusion ?? 0 }))
        .sort((a, b) => a.inclusion - b.inclusion).slice(0, 15),
    } : null,
    combos: combos.map(c => ({ id: c.combo_id, kind: c.kind, cards: parseJSON<string[]>(c.cards, []), missing: parseJSON<string[]>(c.missing, []), produces: c.produces })),
    history: versions.map(v => ({ ...v, changes: changes.filter(ch => ch.version_id === v.id) })),
    journal: journal.map(j => ({ ...j, cards: parseJSON<string[]>(j.cards, []) })),
  }
})
