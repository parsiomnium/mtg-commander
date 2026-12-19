// Pedir a Claude una revisión del mazo. La tarea programada la atiende y publica la revisión en la web.
export default defineEventHandler(async (event) => {
  await requireAdmin(event)
  const id = Number(getRouterParam(event, 'id'))
  await requireDeckOwner(event, id)
  const b = await readBody<{ note?: string }>(event).catch(() => ({} as any))
  const open = await first<any>(event, 'SELECT id FROM review_requests WHERE deck_id = ? AND done_at IS NULL', id)
  if (open) await run(event, 'UPDATE review_requests SET note = COALESCE(?, note) WHERE id = ?', b?.note ? String(b.note).slice(0, 500) : null, open.id)
  else await run(event, 'INSERT INTO review_requests (deck_id, note, created_at) VALUES (?,?,?)', id, b?.note ? String(b.note).slice(0, 500) : null, nowIso())
  return { ok: true }
})
