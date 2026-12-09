// Ficha de carta global: cualquier nombre de carta en la web abre el mismo modal (ver <CardLink>).
export function useCardView() {
  const list = useState<any[]>('card-view-list', () => [])
  const index = useState<number>('card-view-index', () => -1)
  function open(card: string | Record<string, any>, others: (string | Record<string, any>)[] = []) {
    const norm = (c: string | Record<string, any>) => (typeof c === 'string' ? { name: c } : c)
    const items = (others.length ? others : [card]).map(norm)
    const name = norm(card).name
    list.value = items
    index.value = Math.max(0, items.findIndex(c => c.name === name))
  }
  return { list, index, open }
}
