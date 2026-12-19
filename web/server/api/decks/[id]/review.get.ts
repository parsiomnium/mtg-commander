// Revisión de Claude del mazo: la última revisión con sus puntos, si hay un pedido pendiente y las anteriores.
export default defineEventHandler(async (event) => {
  const id = Number(getRouterParam(event, 'id'))
  const deck = await first<any>(event, 'SELECT id, current_version_id FROM decks WHERE id = ?', id)
  if (!deck) throw createError({ statusCode: 404, statusMessage: 'Mazo no encontrado' })
  const reviews = await all<any>(event, 'SELECT * FROM reviews WHERE deck_id = ? ORDER BY id DESC LIMIT 6', id)
  const pending = await first<any>(event, 'SELECT id, created_at FROM review_requests WHERE deck_id = ? AND done_at IS NULL ORDER BY id DESC LIMIT 1', id)
  const ids = reviews.map(r => r.id)
  const items = ids.length ? await all<any>(event, `SELECT i.*, ci.oracle_id AS in_oracle, co.oracle_id AS out_oracle, ci.type_line AS in_type, co.type_line AS out_type
    FROM review_items i LEFT JOIN cards ci ON ci.name = i.card_in LEFT JOIN cards co ON co.name = i.card_out
    WHERE i.review_id IN (${ids.map(() => '?').join(',')}) ORDER BY i.review_id DESC, i.pos`, ...ids) : []
  const fx = await latestFx(event)
  const names = [...new Set(items.map(i => i.card_in).filter(Boolean))] as string[]
  const prices = names.length ? await all<any>(event, `SELECT card_name, usd FROM prices WHERE card_name IN (${names.map(() => '?').join(',')})`, ...names) : []
  const usd = new Map(prices.map(p => [p.card_name, p.usd]))
  const shape = (r: any) => ({
    id: r.id, summary: r.summary, createdAt: r.created_at,
    questions: parseJSON<any[]>(r.questions, []).map(q => typeof q === 'string' ? { q, options: [] } : q),
    answers: parseJSON<Record<string, string>>(r.answers, {}),
    outdated: r.version_id !== deck.current_version_id,
    items: items.filter(i => i.review_id === r.id).map(i => ({
      id: i.id, kind: i.kind, cardIn: i.card_in, cardOut: i.card_out, src: i.src, area: i.area, short: i.short, reason: i.reason, status: i.status, answer: i.answer,
      inOracle: i.in_oracle, outOracle: i.out_oracle, inType: i.in_type, outType: i.out_type,
      clp: i.card_in && usd.get(i.card_in) != null && fx ? Math.round(usd.get(i.card_in) * fx.clp_per_usd) : null,
    })),
  })
  return { latest: reviews[0] ? shape(reviews[0]) : null, older: reviews.slice(1).map(shape), pending: pending ? { createdAt: pending.created_at } : null }
})
