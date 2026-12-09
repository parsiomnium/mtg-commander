// Guarda el perfil de estrategia del mazo y pide un análisis (las sugerencias lo usan).
export default defineEventHandler(async (event) => {
  await requireAdmin(event)
  const id = Number(getRouterParam(event, 'id'))
  await requireDeckOwner(event, id)
  const b = await readBody<any>(event)
  const num = (v: any, d: number, max: number) => Math.max(0, Math.min(max, Math.round(Number(v ?? d)) || 0))
  const profile = {
    mana: { on: !!b?.mana?.on, ramp_equiv: num(b?.mana?.ramp_equiv, 4, 20), lands_less: num(b?.mana?.lands_less, 3, 10) },
    draw: { on: !!b?.draw?.on, robo_less: num(b?.draw?.robo_less, 2, 8) },
    few_lands: !!b?.few_lands,
  }
  await run(event, 'UPDATE decks SET profile = ? WHERE id = ?', JSON.stringify(profile), id)
  await requestAnalysis(event)
  return { ok: true }
})
