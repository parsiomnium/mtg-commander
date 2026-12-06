// Una tinta por mazo, a partir de su identidad de color (estilo calcomanía de un solo color).
const HEX: Record<string, string> = { W: '#D9A400', U: '#1F3BFF', B: '#6A2FD6', R: '#FF4A1C', G: '#2FA52A' }
// Versión legible como texto sobre papel gris
const INK: Record<string, string> = { W: '#8A6A00', U: '#1F3BFF', B: '#6A2FD6', R: '#D93A10', G: '#22801F' }

export function deckColors(identity: string | null | undefined) {
  const cols = 'WUBRG'.split('').filter(c => identity?.includes(c))
  const main = cols.find(c => c !== 'W') ?? cols[0] ?? 'C'
  const hex = (c: string) => HEX[c] ?? '#8E8A7E'
  const glows = (cols.length ? cols : ['C']).map((c, i) => {
    const pos = [['28%', '30%'], ['72%', '62%'], ['50%', '90%'], ['15%', '75%'], ['85%', '20%']][i]!
    return `radial-gradient(circle at ${pos[0]} ${pos[1]}, ${hex(c)} 0, transparent 48%)`
  }).join(', ')
  return {
    accent: INK[main] ?? '#141414',
    hex: hex(main),
    soft: hex(main) + '1F',
    // La capa final debe ser una imagen (un color suelto invalida toda la propiedad background-image)
    art: `${glows}, linear-gradient(#1A1A1D, #1A1A1D)`,
    stripe: hex(main),
  }
}

// Código tipo etiqueta: KWIA-001 / GW
export function deckCode(d: { id: number | string, slug?: string | null, name?: string | null, identity?: string | null }) {
  const base = (d.slug || d.name || 'MAZO').replace(/[^a-z0-9]/gi, '').slice(0, 4).toUpperCase()
  return `${base}-${String(d.id).padStart(3, '0')} / ${d.identity || 'C'}`
}
