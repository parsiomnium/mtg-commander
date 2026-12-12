// Vista «Redistribuir»: el mejor destino de cada carta disponible (copia libre o de un mazo que puede cederla)
// entre los mazos prioridad y proyecto. Lo calcula el job en cada análisis.
export default defineEventHandler(async (event) => {
  const uid = (await viewUser(event)).id
  const rows = await all<any>(event, 'SELECT data, computed_at FROM redistribution WHERE user_id = ? ORDER BY net DESC', uid)
  const items = rows.map(r => parseJSON<any>(r.data, null)).filter(Boolean)
  const info = await cardsByName(event, [...new Set(items.flatMap((i: any) => [i.card, i.out].filter(Boolean)))])
  return {
    computedAt: rows[0]?.computed_at ?? null,
    items: items.map((i: any) => ({ ...i, oracleId: info.get(i.card)?.oracle_id ?? null, type: info.get(i.card)?.type_line ?? null,
      outOracleId: i.out ? info.get(i.out)?.oracle_id ?? null : null })),
  }
})
