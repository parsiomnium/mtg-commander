// Colores de un mazo a partir de su identidad de color, para teñir la vista del mazo.
const HEX: Record<string, string> = { W: '#E8D9A8', U: '#2F6DB5', B: '#4B3F57', R: '#D2502F', G: '#2E8B57' }
const INK: Record<string, string> = { W: '#7A6626', U: '#1F4F8F', B: '#4B3F57', R: '#A63A1D', G: '#1F7A49' }
const DARK: Record<string, string> = { W: '#3A3420', U: '#14243F', B: '#1D1824', R: '#3B160C', G: '#102118' }

export function deckColors(identity: string | null | undefined) {
  const cols = 'WUBRG'.split('').filter(c => identity?.includes(c))
  if (!cols.length) cols.push('C')
  const main = cols.find(c => c !== 'W') ?? cols[0]!
  const hex = (c: string) => HEX[c] ?? '#8E8A7E'
  const glows = cols.map((c, i) => {
    const pos = [['22%', '28%'], ['78%', '36%'], ['50%', '88%'], ['15%', '75%'], ['85%', '80%']][i]!
    return `radial-gradient(circle at ${pos[0]} ${pos[1]}, ${hex(c)} 0, transparent 48%)`
  }).join(', ')
  return {
    accent: INK[main] ?? '#1F2A44',
    soft: (HEX[main] ?? '#8E8A7E') + '1F',
    art: `${glows}, linear-gradient(160deg, ${DARK[main] ?? '#23222B'}, #17171C)`,
    stripe: `linear-gradient(90deg, ${cols.map(hex).join(', ')}${cols.length === 1 ? ', ' + hex(cols[0]!) : ''})`,
  }
}
