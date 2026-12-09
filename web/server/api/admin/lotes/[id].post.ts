// Revisar y aplicar un lote: { action: 'item', itemId, name?, quantity?, removed? } | 'agregar' | 'deshacer' | 'descartar'
export default defineEventHandler(async (event) => {
  const me = await requireAdmin(event)
  const id = Number(getRouterParam(event, 'id'))
  const batch = await first<any>(event, 'SELECT * FROM import_batches WHERE id = ?', id)
  if (!batch) throw createError({ statusCode: 404, statusMessage: 'Lote no encontrado' })
  if (batch.user_id !== me.id) throw createError({ statusCode: 403, statusMessage: 'Ese lote es de otro perfil' })
  const body = await readBody<{ action: string, itemId?: number, name?: string, quantity?: number, removed?: boolean }>(event)
  const ts = nowIso()

  if (body.action === 'item') {
    if (batch.status !== 'pendiente') throw createError({ statusCode: 409, statusMessage: 'El lote ya se aplicó' })
    const item = await first<any>(event, 'SELECT * FROM import_items WHERE id = ? AND batch_id = ?', Number(body.itemId), id)
    if (!item) throw createError({ statusCode: 404, statusMessage: 'Carta no encontrada en el lote' })
    let name = item.card_name, status = item.status, note = item.note
    if (body.name !== undefined) {
      const n = String(body.name).trim()
      if (!n) throw createError({ statusCode: 400, statusMessage: 'Falta el nombre' })
      takePendingNames()
      const notFound = await ensureCards(event, [n])
      const busy = takePendingNames()
      if (notFound.length && !busy.length) throw createError({ statusCode: 400, statusMessage: `Scryfall no reconoce «${n}»` })
      const real = (await first<{ name: string }>(event, 'SELECT c.name FROM cards c WHERE c.name = ? UNION ALL SELECT c.name FROM card_names cn JOIN cards c ON c.oracle_id = cn.oracle_id WHERE cn.name = ? LIMIT 1', n, n))?.name ?? n
      name = real; status = 'ok'; note = item.raw && item.raw !== real ? `Leído «${item.raw}»` : null
    }
    const quantity = body.quantity !== undefined ? Math.max(0, Math.min(99, Math.floor(Number(body.quantity) || 0))) : (item.status === 'no' && name ? 1 : item.quantity)
    const removed = body.removed !== undefined ? (body.removed ? 1 : 0) : item.removed
    await run(event, 'UPDATE import_items SET card_name = ?, status = ?, note = ?, quantity = ?, removed = ? WHERE id = ?', name, status, note, quantity, removed, item.id)
    return { ok: true }
  }

  if (body.action === 'descartar') {
    if (batch.status !== 'pendiente') throw createError({ statusCode: 409, statusMessage: 'Solo se descarta un lote pendiente' })
    await run(event, "UPDATE import_batches SET status = 'descartado', applied_at = ? WHERE id = ?", ts, id)
    return { ok: true }
  }

  const items = await all<{ card_name: string, q: number }>(event, `SELECT card_name, SUM(quantity) AS q FROM import_items
    WHERE batch_id = ? AND removed = 0 AND status = 'ok' AND card_name IS NOT NULL AND quantity > 0 GROUP BY card_name`, id)
  const total = items.reduce((a, b) => a + b.q, 0)

  if (body.action === 'agregar') {
    if (batch.status !== 'pendiente') throw createError({ statusCode: 409, statusMessage: 'El lote ya se aplicó' })
    const open = await first<{ n: number }>(event, "SELECT COUNT(*) AS n FROM import_items WHERE batch_id = ? AND removed = 0 AND status IN ('duda', 'no')", id)
    if (open?.n) throw createError({ statusCode: 409, statusMessage: `Quedan ${open.n} por revisar: elige la carta o quítala del lote` })
    // De a 16 cartas por sentencia (límite de 100 parámetros) y todo en una sola llamada a la base
    const stmts = insertMany('inventory', ['user_id', 'card_name', 'free_qty', 'known', 'source', 'updated_at'],
      items.map(i => [me.id, i.card_name, i.q, 1, 'importacion', ts]),
      'ON CONFLICT(user_id, card_name) DO UPDATE SET free_qty = inventory.free_qty + excluded.free_qty, known = 1, updated_at = excluded.updated_at')
    stmts.push({ sql: "UPDATE import_batches SET status = 'agregado', applied_at = ? WHERE id = ?", params: [ts, id] })
    stmts.push({ sql: "INSERT INTO collection_log (user_id, kind, delta, batch_id, note, created_at) VALUES (?, 'lote', ?, ?, ?, ?)",
      params: [me.id, total, id, `${batch.label}: ${items.length} cartas distintas`, ts] })
    await batch_(event, stmts)
    const analysis = await requestAnalysis(event)
    return { ok: true, added: total, distinct: items.length, analysis }
  }

  if (body.action === 'deshacer') {
    if (batch.status !== 'agregado') throw createError({ statusCode: 409, statusMessage: 'Solo se deshace un lote agregado' })
    const stmts = items.map(i => ({ sql: 'UPDATE inventory SET free_qty = MAX(0, free_qty - ?), updated_at = ? WHERE user_id = ? AND card_name = ?', params: [i.q, ts, me.id, i.card_name] }))
    stmts.push({ sql: "UPDATE import_batches SET status = 'deshecho' WHERE id = ?", params: [id] })
    stmts.push({ sql: "INSERT INTO collection_log (user_id, kind, delta, batch_id, note, created_at) VALUES (?, 'deshacer', ?, ?, ?, ?)",
      params: [me.id, -total, id, `Deshecho ${batch.label}`, ts] })
    await batch_(event, stmts)
    return { ok: true, removed: total }
  }
  throw createError({ statusCode: 400, statusMessage: 'Acción desconocida' })
})

// db.batch de D1 en tandas de 50 sentencias
async function batch_(event: any, stmts: { sql: string, params: unknown[] }[]) {
  for (let i = 0; i < stmts.length; i += 50) await batch(event, stmts.slice(i, i + 50))
}
