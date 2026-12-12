// Pesos del motor y de los niveles. Rigen desde el próximo job diario.
const KEYS = ['weight_inclusion', 'weight_synergy', 'weight_deficit', 'tier_weight_principal', 'tier_weight_secundario', 'min_gain', 'weight_strategy', 'weight_role']

export default defineEventHandler(async (event) => {
  await requireOwner(event)
  const body = await readBody<Record<string, number>>(event)
  const stmts = Object.entries(body ?? {})
    .filter(([k, v]) => KEYS.includes(k) && Number.isFinite(Number(v)) && Number(v) >= 0)
    .map(([k, v]) => ({ sql: 'INSERT INTO settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value', params: [k, String(Number(v))] }))
  await batch(event, stmts)
  return { ok: true, updated: stmts.length }
})
