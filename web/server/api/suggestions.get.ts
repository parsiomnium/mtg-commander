// Sugerencias del job diario. ?status=nueva (por defecto) | descartada | pospuesta | aplicada | todas
export default defineEventHandler(async (event) => {
  const status = String(getQuery(event).status ?? 'nueva')
  const view = await viewUser(event)
  if (status === 'conteo') { // solo los números (para el menú): mucho más liviano
    const counts = await all<{ status: string, n: number }>(event, 'SELECT status, COUNT(*) AS n FROM suggestions WHERE deck_id IN (SELECT id FROM decks WHERE user_id = ?) GROUP BY status', view.id)
    return { counts: Object.fromEntries(counts.map(c => [c.status, c.n])) }
  }
  const rows = status === 'todas'
    ? await all<any>(event, 'SELECT * FROM suggestions WHERE deck_id IN (SELECT id FROM decks WHERE user_id = ?) ORDER BY gain DESC LIMIT 200', view.id)
    : await all<any>(event, 'SELECT * FROM suggestions WHERE status = ? AND deck_id IN (SELECT id FROM decks WHERE user_id = ?) ORDER BY gain DESC LIMIT 200', status, view.id)
  const fx = await latestFx(event)
  const counts = await all<{ status: string, n: number }>(event, 'SELECT status, COUNT(*) AS n FROM suggestions WHERE deck_id IN (SELECT id FROM decks WHERE user_id = ?) GROUP BY status', view.id)
  const names = [...new Set(rows.flatMap(r => [r.card_name, r.out_name].filter(Boolean)))]
  // Opciones extra para sacar (para su miniatura)
  const altNames = [...new Set(rows.flatMap(r => (parseJSON<any>(r.detail, {}).alternatives ?? []).map((a: any) => a.name).filter(Boolean)))]
  // Filtrado aquí (no con IN): con muchas cartas se pasaría de los 100 parámetros de D1
  const wanted = new Set(names)
  const history = names.length ? (await all<any>(event, `
    SELECT ch.card_name, ch.direction, ch.reason, ch.created_at, d.name AS deck
    FROM changes ch JOIN decks d ON d.id = ch.deck_id
    WHERE d.user_id = ? ORDER BY ch.id DESC LIMIT 2000`, view.id)).filter(h => wanted.has(h.card_name)).slice(0, 300) : []
  const notes = names.length ? await all<any>(event, `
    SELECT j.id, j.body, j.cards, j.created_at, d.name AS deck FROM journal j JOIN decks d ON d.id = j.deck_id
    WHERE d.user_id = ? ORDER BY j.id DESC LIMIT 500`, view.id) : []
  const info = await cardsByName(event, [...new Set([...names, ...altNames])])
  const identities = Object.fromEntries((await all<{ id: number, color_identity: string }>(event, 'SELECT id, color_identity FROM decks WHERE user_id = ?', view.id)).map(d => [d.id, d.color_identity]))
  const lastRun = await first<any>(event, 'SELECT started_at, finished_at, ok FROM job_runs ORDER BY id DESC LIMIT 1')
  return {
    fx, lastRun,
    counts: Object.fromEntries(counts.map(c => [c.status, c.n])),
    suggestions: rows.map(r => {
      const detail = parseJSON<any>(r.detail, {})
      const related = [r.card_name, r.out_name].filter(Boolean)
      return {
        id: r.id, status: r.status, statusReason: r.status_reason, snoozeUntil: r.snooze_until,
        gain: r.gain, createdAt: r.created_at, updatedAt: r.updated_at, ...detail,
        deck_identity: identities[r.deck_id] ?? '',
        cardInfo: { oracleId: info.get(r.card_name)?.oracle_id ?? null, text: info.get(r.card_name)?.oracle_text ?? null, type: info.get(r.card_name)?.type_line ?? null },
        outInfo: r.out_name ? { oracleId: info.get(r.out_name)?.oracle_id ?? null, text: info.get(r.out_name)?.oracle_text ?? null, type: info.get(r.out_name)?.type_line ?? null } : null,
        outImgs: Object.fromEntries([r.out_name, ...(detail.alternatives ?? []).map((a: any) => a.name)].filter(Boolean)
          .map((n: string) => [n, info.get(n)?.oracle_id ?? null])),
        buyClp: detail.buy?.usd && fx ? Math.round(detail.buy.usd * fx.clp_per_usd) : null,
        history: history.filter(h => related.includes(h.card_name)).slice(0, 10),
        notes: notes.filter(n => parseJSON<string[]>(n.cards, []).some(c => related.includes(c))).slice(0, 10)
          .map(n => ({ id: n.id, body: n.body, deck: n.deck, created_at: n.created_at })),
      }
    // Primero lo que le falta a cada mazo, luego bajar lo que sobra, luego mejoras en la misma función
    }).sort((a: any, b: any) => (a.priority ?? 3) - (b.priority ?? 3) || b.gain - a.gain),
  }
})
