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
  // Mazos con su plan y las «filtradas por el plan» (para las pestañas de Sugerencias)
  const deckRows = await all<any>(event, `SELECT id, name, color_identity, role, priority, plan, target_bracket FROM decks WHERE user_id = ?
    ORDER BY CASE role WHEN 'prioridad' THEN 0 WHEN 'proyecto' THEN 1 WHEN 'donante' THEN 2 ELSE 3 END, COALESCE(priority, 99), id`, view.id)
  const ids = deckRows.map(d => d.id)
  const mechRows = ids.length ? await all<any>(event, `SELECT deck_id, mechanic FROM deck_mechanics WHERE deck_id IN (${ids.map(() => '?').join(',')})`, ...ids) : []
  const filtRows = ids.length ? await all<any>(event, `SELECT deck_id, data, computed_at FROM deck_insights WHERE kind = 'plan_filtered' AND deck_id IN (${ids.map(() => '?').join(',')})`, ...ids) : []
  const decks = deckRows.map(d => ({
    id: d.id, name: d.name, identity: d.color_identity, role: d.role ?? 'donante', bracket: d.target_bracket,
    plan: readPlan(d.plan), mechanics: mechRows.filter(m => m.deck_id === d.id).map(m => MECHANICS[m.mechanic]?.label ?? m.mechanic),
    filtered: parseJSON<any[]>(filtRows.find(f => f.deck_id === d.id)?.data ?? null, []),
  }))
  return {
    fx, lastRun, decks, planOptions: PLAN_OPTIONS,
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
    // Ordenadas por ganancia real (el plan ya filtró lo que no sirve)
    }).sort((a: any, b: any) => b.gain - a.gain),
  }
})
