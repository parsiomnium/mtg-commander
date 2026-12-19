// Corrige los promedios de EDHREC cuando el comandante viene de un precon. Igual que job/mtgjob/precon_adjust.py.
// share = cuartil bajo de la inclusión de las cartas del precon que no son tierra (las de relleno solo las juega
// quien tiene el precon); promedio sin precon = (promedio − share × precon) / (1 − share).
const ROLE_KEYS = ['ramp', 'robo', 'removal', 'wipes', 'proteccion', 'tutores', 'counters']
export function preconShare(inclusions: number[]): number {
  if (inclusions.length < 20) return 0
  const v = [...inclusions].sort((a, b) => a - b)
  const q = v[Math.floor(v.length / 4)]! / 100
  return q < 0.1 ? 0 : Math.min(q, 0.85)
}
export function preconCorrect(avgs: Record<string, number>, s: number, counts: Record<string, number>): Record<string, number> {
  if (!s || !avgs) return avgs
  const out = { ...avgs }
  for (const k of ROLE_KEYS) if (typeof avgs[k] === 'number') out[k] = Math.max(0, Math.round((avgs[k]! - s * (counts[k] ?? 0)) / (1 - s)))
  return out
}
