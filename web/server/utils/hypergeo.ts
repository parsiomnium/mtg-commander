// Probabilidad exacta de robar cartas (distribución hipergeométrica). Misma función en app/utils/hypergeo.ts.
const LF: number[] = [0]
function lnFact(n: number): number {
  for (let i = LF.length; i <= n; i++) LF[i] = LF[i - 1]! + Math.log(i)
  return LF[n]!
}
function lnChoose(n: number, k: number): number {
  return k < 0 || k > n ? -Infinity : lnFact(n) - lnFact(k) - lnFact(n - k)
}
/** P(X ≥ atLeast) al ver `seen` cartas de un mazo de `deck` con `hits` cartas buscadas. */
export function probAtLeast(deck: number, hits: number, seen: number, atLeast = 1): number {
  if (atLeast <= 0) return 1
  if (hits <= 0 || seen <= 0) return 0
  const n = Math.min(seen, deck)
  let below = 0
  for (let x = 0; x < atLeast; x++) below += Math.exp(lnChoose(hits, x) + lnChoose(deck - hits, n - x) - lnChoose(deck, n))
  return Math.max(0, Math.min(1, 1 - below))
}

/**
 * Probabilidad de tener `atLeast` fuentes al ver `seen` cartas, haciendo mulligan cuando la mano inicial (7)
 * no trae ninguna fuente del color, hasta `mulligans` veces (London: siempre se miran 7; las que se ponen
 * abajo no son fuentes). La última mano se queda igual.
 */
export function probWithMulligans(deck: number, hits: number, seen: number, atLeast: number, mulligans: number): number {
  if (atLeast <= 0) return 1
  if (hits <= 0) return 0
  const lnc = (n: number, k: number) => lnChoose(n, k)
  const pmf = (j: number) => Math.exp(lnc(hits, j) + lnc(deck - hits, 7 - j) - lnc(deck, 7))
  const later = Math.max(0, seen - 7)
  const succ = (j: number) => (j >= atLeast ? 1 : probAtLeast(deck - 7, hits - j, later, atLeast - j))
  let keep = 0, pKeep = 0
  for (let j = 1; j <= Math.min(7, hits); j++) { const p = pmf(j); pKeep += p; keep += p * succ(j) }
  const any = probAtLeast(deck, hits, seen, atLeast)
  const q = 1 - pKeep
  let total = 0, w = 1
  for (let k = 0; k < mulligans; k++) { total += w * keep; w *= q }
  return Math.max(0, Math.min(1, total + w * any))
}
