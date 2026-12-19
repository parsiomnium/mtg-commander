// Respuesta a una pregunta de la revisión de Claude (una opción con un toque).
export default defineEventHandler(async (event) => {
  await requireAdmin(event)
  const b = await readBody<{ reviewId: number, idx: number, value: string | null }>(event)
  const r = await first<any>(event, 'SELECT id, deck_id, answers FROM reviews WHERE id = ?', Number(b?.reviewId))
  if (!r) throw createError({ statusCode: 404, statusMessage: 'No existe esa revisión' })
  await requireDeckOwner(event, r.deck_id)
  const a = parseJSON<Record<string, string>>(r.answers, {})
  if (b.value) a[String(Number(b.idx))] = String(b.value).slice(0, 200); else delete a[String(Number(b.idx))]
  await run(event, 'UPDATE reviews SET answers = ? WHERE id = ?', JSON.stringify(a), r.id)
  return { ok: true }
})
