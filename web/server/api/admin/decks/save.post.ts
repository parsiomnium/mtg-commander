// Guarda una versión nueva del mazo (o crea el mazo) con los motivos opcionales por carta.
export default defineEventHandler(async (event) => {
  const me = await requireAdmin(event)
  const body = await readBody<{ text: string, deckId?: number, tier?: string, reasons?: Record<string, string>, note?: string }>(event)
  if (!body?.text?.trim()) throw createError({ statusCode: 400, statusMessage: 'La lista está vacía' })
  if (body.deckId) await requireDeckOwner(event, Number(body.deckId))
  return saveDeckVersion(event, { ...body, userId: me.id })
})
