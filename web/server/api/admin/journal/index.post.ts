// Nota de bitácora. Las cartas del mazo nombradas en el texto quedan ligadas a la nota.
export default defineEventHandler(async (event) => {
  const body = await readBody<{ deckId: number, body: string }>(event)
  await requireDeckOwner(event, Number(body?.deckId))
  const text = body?.body?.trim()
  if (!text) throw createError({ statusCode: 400, statusMessage: 'La nota está vacía' })
  const deckNames = Object.keys(await currentList(event, body.deckId))
  const lower = text.toLowerCase()
  const mentioned = deckNames.filter(n => !BASIC_LANDS.has(n) && lower.includes(n.toLowerCase().split(' // ')[0]!))
  const row = await first<{ id: number }>(event, 'INSERT INTO journal (deck_id, body, cards, created_at) VALUES (?,?,?,?) RETURNING id',
    body.deckId, text, JSON.stringify(mentioned), nowIso())
  return { id: row?.id, cards: mentioned }
})
