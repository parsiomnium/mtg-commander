import catalog from './mechanics-catalog.json'

// Mecánicas clave que se pueden elegir en un mazo (el mismo catálogo usa el job: job/mtgjob/mechanics.json).
export const MECHANICS = catalog as Record<string, { label: string, q: string }>
