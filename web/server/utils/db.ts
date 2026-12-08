import type { H3Event } from 'h3'

export function useDB(event: H3Event): D1Database {
  const db = (event.context as any).cloudflare?.env?.DB as D1Database | undefined
  if (!db) throw createError({ statusCode: 500, statusMessage: 'Falta la base D1 (binding DB)' })
  return db
}

export function envVar(event: H3Event, name: string): string {
  return ((event.context as any).cloudflare?.env?.[name] as string | undefined) ?? ''
}

// Medición: cuántas consultas, cuánto esperó el Worker y cuánto tardó SQLite (encabezado Server-Timing).
function track(event: H3Event, t0: number, sqlMs = 0, region = '', rows = 0) {
  const t = ((event.context as any)._db ??= { n: 0, wait: 0, sql: 0, rows: 0 })
  t.rows += rows
  if (region) t.region = region
  t.n++; t.wait += Date.now() - t0; t.sql += sqlMs
}

export async function all<T = Record<string, any>>(event: H3Event, sql: string, ...params: unknown[]): Promise<T[]> {
  const t0 = Date.now()
  const res = await useDB(event).prepare(sql).bind(...params).all<T>()
  track(event, t0, (res.meta as any)?.duration ?? 0, (res.meta as any)?.served_by_region ?? '', (res.meta as any)?.rows_read ?? 0)
  return res.results ?? []
}

export async function first<T = Record<string, any>>(event: H3Event, sql: string, ...params: unknown[]): Promise<T | null> {
  const t0 = Date.now()
  const res = await useDB(event).prepare(sql).bind(...params).all<T>()
  track(event, t0, (res.meta as any)?.duration ?? 0, (res.meta as any)?.served_by_region ?? '', (res.meta as any)?.rows_read ?? 0)
  return res.results?.[0] ?? null
}

export async function run(event: H3Event, sql: string, ...params: unknown[]) {
  return useDB(event).prepare(sql).bind(...params).run()
}

/** Varias sentencias en una transacción de D1. */
export async function batch(event: H3Event, statements: { sql: string, params: unknown[] }[]) {
  if (!statements.length) return []
  const db = useDB(event)
  return db.batch(statements.map(s => db.prepare(s.sql).bind(...s.params)))
}

/** INSERT de muchas filas respetando el límite de 100 parámetros por sentencia de D1. */
export function insertMany(table: string, columns: string[], rows: unknown[][], tail = '') {
  const perChunk = Math.max(1, Math.floor(100 / columns.length))
  const out: { sql: string, params: unknown[] }[] = []
  const ph = '(' + columns.map(() => '?').join(',') + ')'
  for (let i = 0; i < rows.length; i += perChunk) {
    const part = rows.slice(i, i + perChunk)
    out.push({
      sql: `INSERT INTO ${table} (${columns.join(',')}) VALUES ${part.map(() => ph).join(',')} ${tail}`,
      params: part.flat(),
    })
  }
  return out
}

export const nowIso = () => new Date().toISOString().replace(/\.\d{3}Z$/, 'Z')

export function parseJSON<T>(text: string | null | undefined, fallback: T): T {
  try { return text ? JSON.parse(text) as T : fallback } catch { return fallback }
}
