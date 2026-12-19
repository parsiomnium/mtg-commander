// Trae una carta a este mazo desde otro mazo (ese mazo queda con el espacio libre) o desde una copia libre.
// { card, fromDeckId?: number | null, out?: string | null } — out: carta de este mazo que sale (queda como copia libre).
export default defineEventHandler(async (event) => {
  const me = await requireAdmin(event)
  const id = Number(getRouterParam(event, 'id'))
  await requireDeckOwner(event, id)
  const b = await readBody<{ card: string, fromDeckId?: number | null, out?: string | null, reason?: string }>(event)
  const card = String(b?.card ?? '').trim()
  if (!card) throw createError({ statusCode: 400, statusMessage: 'Falta la carta' })
  const target = await first<any>(event, 'SELECT name FROM decks WHERE id = ?', id)
  const out = b?.out ? String(b.out).trim() : null
  const done: string[] = []
  if (b?.fromDeckId) {
    const from = Number(b.fromDeckId)
    await requireDeckOwner(event, from)
    const donor = await first<any>(event, 'SELECT name FROM decks WHERE id = ?', from)
    await editDeckCards(event, me.id, from, { remove: [card] }, `Se movió ${card} a ${target?.name}`, { [card]: `Movida a ${target?.name}` })
    done.push(`${donor?.name}: sale ${card} (queda un espacio libre)`)
  }
  await editDeckCards(event, me.id, id, { add: [card], remove: out ? [out] : [] },
    `Entra ${card}${out ? `, sale ${out}` : ''}`, { [card]: String(b?.reason ?? '').slice(0, 120) || 'Por mecánica clave', ...(out ? { [out]: `Sale para que entre ${card}` } : {}) })
  done.push(`${target?.name}: entra ${card}${out ? `, sale ${out} (queda como copia libre)` : ''}`)
  await requestAnalysis(event)
  return { ok: true, done }
})
