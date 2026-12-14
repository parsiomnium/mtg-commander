// Correcciones del anuncio del 14-12-2026 sobre la marca game_changer de Scryfall. Igual a job/mtgjob/gamechangers.py.
const ADDED = new Set(['Griselbrand', 'Sylvan Primordial', 'Entomb', 'Demonic Consultation', 'Tainted Pact', 'Displacer Kitten', 'Mana Drain', 'Mox Opal', 'Mox Amber', 'Gemstone Caverns'])
const OFF = new Set(['Biorhythm', 'Coalition Victory', 'Consecrated Sphinx', 'Panoptic Mirror', 'Sol Ring'])
export function isGameChanger(name: string, flag?: boolean | null): boolean {
  if (OFF.has(name)) return false
  return ADDED.has(name) || !!flag
}
