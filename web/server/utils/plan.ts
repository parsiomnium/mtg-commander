// Plan del mazo (mismas claves que job/mtgjob/plan.py): cómo gana, qué pide el comandante, recursos que gasta y que cuida.
export const PLAN_OPTIONS = {
  wins: [['veneno', 'Veneno'], ['combate', 'Daño de combate'], ['drenar', 'Drenar vidas'], ['combo', 'Combo'], ['remates', 'Remates grandes'], ['moler', 'Moler']],
  wants: [['ataque', 'Criaturas que ataquen'], ['fichas', 'Fichas'], ['vida', 'Ganar vida'], ['contadores', 'Contadores'], ['sacrificio', 'Sacrificar'], ['entra', 'Criaturas que entran']],
  spends: [['contadores_m1', 'Contadores −1/−1'], ['vida', 'Vidas propias'], ['criaturas', 'Criaturas propias'], ['mano', 'Mano propia'], ['cementerio', 'Cementerio propio']],
} as const
export type Plan = { wins: string[], wants: string[], spends: string[], protects: string[], protected: string[] }
const KEYS = ['wins', 'wants', 'spends', 'protects', 'protected'] as const
const valid = (k: string) => new Set((k === 'protects' ? PLAN_OPTIONS.spends : (PLAN_OPTIONS as any)[k] ?? []).map((o: any) => o[0]))

export function cleanPlan(raw: any): Plan | null {
  if (!raw || typeof raw !== 'object') return null
  const p: any = {}
  for (const k of KEYS) {
    const arr = Array.isArray(raw[k]) ? raw[k].map(String) : []
    p[k] = k === 'protected' ? [...new Set(arr.map((s: string) => s.trim()).filter(Boolean))].slice(0, 20) : [...new Set(arr)].filter(x => valid(k).has(x as string))
  }
  p.protects = p.protects.filter((x: string) => !p.spends.includes(x))
  return p.wins.length || p.wants.length || p.spends.length || p.protects.length ? p : null
}

export function readPlan(raw: string | null | undefined): Plan | null {
  return cleanPlan(parseJSON<any>(raw ?? null, null))
}

// Propuesta automática (sin guardar): de las mecánicas clave y el texto del comandante.
export function draftPlan(commanderTexts: (string | null | undefined)[], mechanics: string[]): Plan {
  const t = commanderTexts.filter(Boolean).join('\n').toLowerCase()
  const wins = new Set<string>(), wants = new Set<string>(), spends = new Set<string>()
  if (mechanics.some(m => ['infectar', 'proliferar', 'veneno'].includes(m)) || /\binfect\b|\btoxic\b|poison/.test(t)) wins.add('veneno')
  if (mechanics.includes('ataque') || /creatures you control (get|have) \+|attacks/.test(t)) wins.has('veneno') || wins.add('combate')
  if (/opponent loses|each opponent loses/.test(t)) wins.add('drenar')
  if (/attacks?\b/.test(t)) wants.add('ataque')
  if (/create[^.]*token/.test(t)) wants.add('fichas')
  if (/whenever you gain life/.test(t)) wants.add('vida')
  if (/\+1\/\+1 counter|proliferate/.test(t)) wants.add('contadores')
  if (/sacrifice|dies/.test(t)) { wants.add('sacrificio'); spends.add('criaturas') }
  if (/creature[^.]*enters/.test(t)) wants.add('entra')
  if (/-1\/-1 counter/.test(t) || wins.has('veneno')) spends.add('contadores_m1')
  if (/pay \d+ life|lose \d+ life/.test(t)) spends.add('vida')
  return { wins: [...wins], wants: [...wants].slice(0, 2), spends: [...spends], protects: [], protected: [] }
}
