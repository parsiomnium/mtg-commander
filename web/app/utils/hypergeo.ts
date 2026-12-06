// Probabilidad exacta de robar cartas (distribución hipergeométrica). Misma función en server/utils/hypergeo.ts.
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
