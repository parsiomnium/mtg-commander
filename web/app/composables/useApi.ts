// useFetch con caché en el navegador: al volver a una vista se muestra al tiro lo último que se vio
// y se actualiza por detrás. Las recargas manuales (refresh) y los filtros (watch) siempre piden datos nuevos.
export const useApi = ((url: any, opts: any = {}) => {
  let fromCache = false
  const r = useFetch(url, {
    ...opts,
    getCachedData(key: string, app: any, ctx: any) {
      if (ctx?.cause && ctx.cause !== 'initial') return undefined
      const d = app.payload.data[key] ?? app.static.data[key]
      if (d !== undefined && !app.isHydrating) fromCache = true
      return d
    },
  })
  if (import.meta.client) onMounted(() => { if (fromCache) r.refresh() })
  return r
}) as typeof useFetch
