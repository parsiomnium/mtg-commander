// Brackets y Game Changers según el anuncio oficial del 14-12-2026. Igual a job/mtgjob/gamechangers.py.
export const BRACKET_RULES_AT = '14-12-2026'
export const BRACKET_URL = 'https://magic.wizards.com/en/news/announcements/commander-brackets-beta-update-december-14-2026'
export const BRACKETS = [
  { n: 1, name: 'Exhibition', turns: '~9', gc: '0', fast: '—', combos: 'No', extra: 'Máx. 1', mld: 'No' },
  { n: 2, name: 'Battlecruiser', turns: '~8', gc: '0', fast: '—', combos: 'No', extra: 'Máx. 1', mld: 'No' },
  { n: 3, name: 'Clash', turns: '~7', gc: 'Hasta 3', fast: '0', combos: 'No, en ningún turno', extra: 'Máx. 1', mld: 'No' },
  { n: 4, name: 'High-Power', turns: '~5', gc: 'Hasta 6', fast: 'Máx. 3', combos: 'Sí', extra: 'Sí', mld: 'No' },
  { n: 5, name: 'Unlimited', turns: '—', gc: 'Sin límite', fast: 'Sin límite', combos: 'Sí', extra: 'Sí', mld: 'Sí' },
] as const
export const bracketName = (n?: number | null) => BRACKETS.find(b => b.n === n)?.name ?? ''
export const GC_LIMIT: Record<string, number | null> = { 1: 0, 2: 0, 3: 3, 4: 6, 5: null }
export const GC_ADDED = ['Griselbrand', 'Sylvan Primordial', 'Entomb', 'Demonic Consultation', 'Tainted Pact', 'Displacer Kitten', 'Mana Drain', 'Mox Opal', 'Mox Amber', 'Gemstone Caverns']
export const GC_REMOVED = ['Biorhythm', 'Coalition Victory', 'Consecrated Sphinx', 'Panoptic Mirror']
export const FAST_MANA = ['Ancient Tomb', 'Chrome Mox', "Gaea's Cradle", 'Gemstone Caverns', 'Grim Monolith', "Lion's Eye Diamond", 'Mana Vault', "Mishra's Workshop", 'Mox Amber', 'Mox Diamond', 'Mox Opal', "Serra's Sanctum"]
export const GC_CATEGORIES = [
  { name: 'Disrupción', help: 'Frenan lo que hacen los rivales.', examples: ['Mana Drain'] },
  { name: 'Tutores', help: 'Buscan cartas en la biblioteca.', examples: ['Entomb', 'Demonic Consultation', 'Tainted Pact'] },
  { name: 'Ventaja de recursos', help: 'Dan cartas o maná de más a lo largo de la partida.', examples: ['Griselbrand', 'Sylvan Primordial'] },
  { name: 'Maná rápido permanente', help: 'Clash no permite ninguna; High-Power, máximo 3.', examples: FAST_MANA },
  { name: 'Piezas de combo', help: 'Arman combos fuertes con pocas cartas.', examples: ['Displacer Kitten'] },
]
