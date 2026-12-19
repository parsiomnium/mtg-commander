// Anota una partida de un mazo. Si trae nota, también queda en la bitácora del mazo.
export default defineEventHandler(async (event) => {
  const b = await readBody<{ deckId: number, playedOn?: string, players: number, place?: number | null, turn?: number | null, how?: string, note?: string, cards?: string[], lacked?: string[], feedback?: boolean }>(event)
  const deckId = Number(b.deckId)
  await requireDeckOwner(event, deckId)
  const players = Number(b.players)
  if (!Number.isInteger(players) || players < 2 || players > 8) throw createError({ statusCode: 400, statusMessage: 'Jugadores inválido (2 a 8)' })
  const place = b.place == null ? null : Number(b.place)
  if (place != null && (!Number.isInteger(place) || place < 1 || place > players)) throw createError({ statusCode: 400, statusMessage: 'Lugar inválido' })
  const turn = b.turn == null || (b.turn as any) === '' ? null : Number(b.turn)
  if (turn != null && (!Number.isInteger(turn) || turn < 1 || turn > 40)) throw createError({ statusCode: 400, statusMessage: 'Turno inválido' })
  const playedOn = /^\d{4}-\d{2}-\d{2}$/.test(b.playedOn ?? '') ? b.playedOn! : nowIso().slice(0, 10)
  const cards = (b.cards ?? []).map(c => String(c).trim()).filter(Boolean).slice(0, 10)
  const note = b.note?.trim().slice(0, 1000) || null
  const how = b.how?.trim().slice(0, 120) || null
  const LACK = ['color', 'tierras', 'sobraron_tierras', 'ramp', 'robo', 'removal', 'wipes', 'proteccion', 'criaturas', 'ganar']
  const lacked = [...new Set((b.lacked ?? []).filter(k => LACK.includes(k)))]
  const ts = nowIso()
  await run(event, 'INSERT INTO games (deck_id, played_on, players, place, turn, how, note, cards, lacked, feedback, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
    deckId, playedOn, players, place, turn, how, note, JSON.stringify(cards), JSON.stringify(lacked), b.feedback || lacked.length ? 1 : 0, ts)
  if (note) {
    const head = `Partida ${playedOn} · ${players} jugadores · ${place ? `${place}º` : 'sin lugar'}${turn ? ` · turno ${turn}` : ''}`
    await run(event, 'INSERT INTO journal (deck_id, body, cards, created_at) VALUES (?,?,?,?)', deckId, `${head}\n${note}`, JSON.stringify(cards), ts)
  }
  return { ok: true }
})
