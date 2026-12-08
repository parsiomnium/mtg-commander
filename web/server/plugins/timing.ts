// Encabezado Server-Timing en cada respuesta: total, consultas a D1 (espera y SQL) y región del Worker.
export default defineNitroPlugin((nitro) => {
  nitro.hooks.hook('request', (event) => { (event.context as any)._t0 = Date.now() })
  nitro.hooks.hook('beforeResponse', (event) => {
    const c = event.context as any
    const d = c._db ?? { n: 0, wait: 0, sql: 0 }
    const colo = c.cloudflare?.request?.cf?.colo ?? ''
    try {
      setResponseHeader(event, 'Server-Timing',
        `total;dur=${Date.now() - (c._t0 ?? Date.now())}, db;desc="${d.n} consultas ${d.rows ?? 0} filas";dur=${d.wait}, sql;dur=${Math.round(d.sql)}, colo;desc="${colo}", d1;desc="${d.region ?? ''}"`)
    } catch {}
  })
})
