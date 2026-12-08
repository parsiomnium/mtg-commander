// Nivel de sinergia (EDHREC): 3 = alta (+10 o más), 2 = media (+3 a +9), 1 = baja (+2 o menos), 0 = sin dato.
export function synergyLevel(v: number | null | undefined): 0 | 1 | 2 | 3 {
  if (v == null) return 0
  return v >= 10 ? 3 : v >= 3 ? 2 : 1
}
