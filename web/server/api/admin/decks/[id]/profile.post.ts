// Guarda el perfil de estrategia del mazo y pide un análisis (las sugerencias lo usan).
// Si viene solo { roles } o solo la meta de maná, se mezcla con lo guardado.
export default defineEventHandler(async (event) => {
  await requireAdmin(event)
  const id = Number(getRouterParam(event, 'id'))
  await requireDeckOwner(event, id)
  const prev = parseJSON<any>((await first<any>(event, 'SELECT profile FROM decks WHERE id = ?', id))?.profile, null)
  const body = await readBody<any>(event)
  const b = body?.merge ? { ...(prev ?? {}), ...body } : body
  const num = (v: any, d: number, max: number) => Math.max(0, Math.min(max, Math.round(Number(v ?? d)) || 0))
  const profile = {
    mana: { on: !!b?.mana?.on, ramp_equiv: num(b?.mana?.ramp_equiv, 4, 20), lands_less: num(b?.mana?.lands_less, 3, 10) },
    draw: { on: !!b?.draw?.on, robo_less: num(b?.draw?.robo_less, 2, 8) },
    few_lands: !!b?.few_lands,
    mana_target: Math.max(0.6, Math.min(0.95, Number(b?.mana_target ?? 0.75) || 0.75)),
    mulligans: num(b?.mulligans, 2, 3),
    roles: Object.fromEntries(Object.entries(b?.roles ?? {})
      .filter(([k, v]: [string, any]) => ['ramp', 'robo', 'removal', 'wipes', 'proteccion', 'tutores', 'counters'].includes(k) && (v?.mode === 'none' || v?.mode === 'min'))
      .map(([k, v]: [string, any]) => [k, v.mode === 'none' ? { mode: 'none' } : { mode: 'min', n: num(v.n, 0, 30) }])),
  }
  await run(event, 'UPDATE decks SET profile = ? WHERE id = ?', JSON.stringify(profile), id)
  await requestAnalysis(event)
  return { ok: true }
})
