// Cambio de maná: entra una carta y sale otra. Libre/básica → edita la lista; compra → va a Compras.
export default defineEventHandler(async (event) => {
  const me = await requireAdmin(event)
  const id = Number(getRouterParam(event, 'id'))
  await requireDeckOwner(event, id)
  const body = await readBody<{ add: string, remove: string, src: 'libre' | 'basica' | 'compra' | 'precon' }>(event)
  const add = String(body.add ?? '').trim(), remove = String(body.remove ?? '').trim()
  if (!add || !remove) throw createError({ statusCode: 400, statusMessage: 'Falta qué entra o qué sale' })
  if (body.src === 'compra') {
    await run(event, 'INSERT INTO wishlist (user_id, card_name, deck_id, note, created_at, base_usd) VALUES (?,?,?,?,?,(SELECT usd FROM prices WHERE card_name = ?)) ON CONFLICT(user_id, card_name) DO NOTHING',
      me.id, add, id, `Fuente de maná · por ${remove}`, nowIso(), add)
    return { ok: true, reminder: `${add} quedó en Compras. Cuando esté en la colección, apretar «Aplicar» de nuevo.` }
  }
  if (body.src === 'precon') {
    await editDeckCards(event, me.id, id, { add: [add], remove: [remove] }, `Precon: vuelve ${add}, sale ${remove}`,
      { [add]: 'Vuelve la carta del precon', [remove]: 'Sale para volver al precon' })
    return { ok: true, reminder: `${add} volvió al mazo y salió ${remove}. Haz el mismo cambio con las cartas físicas.` }
  }
  await editDeckCards(event, me.id, id, { add: [add], remove: [remove] }, `Base de maná: entra ${add}, sale ${remove}`,
    { [add]: 'Fuente de maná', [remove]: 'Sale por una fuente de maná' })
  return { ok: true, reminder: 'Lista actualizada. Haz el mismo cambio en Moxfield y con las cartas físicas.' }
})
