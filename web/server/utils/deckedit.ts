import type { H3Event } from 'h3'

/**
 * Cambia cartas de un mazo y guarda una versión nueva (historial, motivos e inventario, igual que «Actualizar lista»).
 * add/remove son nombres (de a una copia). Devuelve lo que cambió.
 */
export async function editDeckCards(event: H3Event, userId: number, deckId: number,
  change: { add?: string[], remove?: string[] }, note: string, reasons?: Record<string, string>) {
  const rows = await all<{ name: string, quantity: number, section: string }>(event,
    'SELECT dc.name, dc.quantity, dc.section FROM decks d JOIN deck_cards dc ON dc.version_id = d.current_version_id WHERE d.id = ?', deckId)
  const main = new Map<string, number>()
  const commanders: string[] = []
  for (const r of rows) {
    if (r.section === 'commander') commanders.push(r.name)
    else main.set(r.name, (main.get(r.name) ?? 0) + r.quantity)
  }
  for (const n of change.remove ?? []) {
    if (!main.has(n)) throw createError({ statusCode: 400, statusMessage: commanders.includes(n) ? 'El comandante no se saca desde aquí' : `${n} no está en el mazo` })
    const q = main.get(n)! - 1
    if (q > 0) main.set(n, q); else main.delete(n)
  }
  for (const n of change.add ?? []) {
    if (main.has(n) && !BASIC_LANDS.has(n)) throw createError({ statusCode: 400, statusMessage: `${n} ya está en el mazo` })
    main.set(n, (main.get(n) ?? 0) + 1)
  }
  const text = [...main].map(([n, q]) => `${q} ${n}`).join('\n') + '\n\n' + commanders.map(c => `1 ${c}`).join('\n')
  return saveDeckVersion(event, { userId, deckId, text, reasons, note })
}
