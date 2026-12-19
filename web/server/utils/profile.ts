/**
 * Perfil de estrategia: cómo funciona el mazo según su comandante y lo que ella confirma.
 * Ajusta los análisis: el motor de maná cuenta como ramp y baja las tierras recomendadas;
 * el motor de robo baja el mínimo de Robo; «pocas tierras a propósito» apaga el aviso de tierras.
 * Sin perfil guardado se usa lo detectado del texto del comandante (y se muestra como sugerencia).
 */
export interface DeckProfile {
  mana: { on: boolean, label: string, ramp_equiv: number, lands_less: number }
  draw: { on: boolean, label: string, robo_less: number }
  few_lands: boolean
  /** Meta de «a tiempo» para la base de maná (0,65–0,9) y mulligans que se hacen buscando el color */
  mana_target: number
  mulligans: number
  /** Elección propia por función: no se juega, o mínimo propio */
  roles: Record<string, { mode: 'none' | 'min', n?: number }>
}

const MANA_RX = /create[^.]*\b(lotus|treasure|gold|powerstone)\b[^.]*token|whenever[^.]*,\s*add\s/i
const DRAW_RX = /whenever[^.]*\bdraw (?:a|one|two|three) cards?|at the beginning of[^.]*\bdraw (?:a|one|two) cards?/i

export function detectProfile(commanderTexts: (string | null | undefined)[]): DeckProfile & { detected: string[] } {
  const text = commanderTexts.filter(Boolean).join('\n')
  const mana = MANA_RX.exec(text)
  const draw = DRAW_RX.test(text)
  const once = /once (each|per) turn/i.test(text)
  const detected: string[] = []
  if (mana) detected.push('mana')
  if (draw) detected.push('draw')
  const trig = /whenever you gain life/i.test(text) ? 'al ganar vida' : /whenever/i.test(text) ? 'por su habilidad' : ''
  return {
    mana: { on: !!mana, label: mana ? `${(mana[1] ?? 'maná').replace(/^./, c => c.toUpperCase())} ${trig}${once ? ' (una vez por turno)' : ''}`.trim() : '',
      ramp_equiv: once ? 4 : 6, lands_less: once ? 3 : 4 },
    draw: { on: draw, label: draw ? 'El comandante roba solo' : '', robo_less: 2 },
    few_lands: false,
    mana_target: 0.75, mulligans: 2, roles: {},
    detected,
  }
}

export function readProfile(stored: string | null | undefined, commanderTexts: (string | null | undefined)[]) {
  const det = detectProfile(commanderTexts)
  const saved = parseJSON<Partial<DeckProfile> | null>(stored ?? null, null)
  if (!saved) return { ...det, saved: false }
  return {
    mana: { ...det.mana, ...(saved.mana ?? {}) },
    draw: { ...det.draw, ...(saved.draw ?? {}) },
    few_lands: !!saved.few_lands,
    mana_target: saved.mana_target ?? 0.75, mulligans: saved.mulligans ?? 2, roles: saved.roles ?? {},
    detected: det.detected, saved: true,
  }
}
