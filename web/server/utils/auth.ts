import type { H3Event } from 'h3'

// Cloudflare Access protege /editar y /api/admin. Además de eso, cada ruta de
// escritura verifica aquí el JWT de Access (firma, audiencia, emisor, vencimiento y correo).

interface Jwk { kid: string, kty: string, n: string, e: string, alg?: string }
let certCache: { at: number, keys: Jwk[] } | null = null

const b64urlToBytes = (s: string) => {
  const pad = s.length % 4 ? '='.repeat(4 - (s.length % 4)) : ''
  const bin = atob(s.replace(/-/g, '+').replace(/_/g, '/') + pad)
  return Uint8Array.from(bin, c => c.charCodeAt(0))
}
const b64urlJson = (s: string) => JSON.parse(new TextDecoder().decode(b64urlToBytes(s)))

async function accessKeys(team: string): Promise<Jwk[]> {
  if (certCache && Date.now() - certCache.at < 3600_000) return certCache.keys
  const res = await fetch(`https://${team}/cdn-cgi/access/certs`)
  if (!res.ok) throw new Error('No pude leer las llaves de Cloudflare Access')
  const body = await res.json() as { keys: Jwk[] }
  certCache = { at: Date.now(), keys: body.keys }
  return body.keys
}

function readToken(event: H3Event): string | null {
  const header = getHeader(event, 'cf-access-jwt-assertion')
  if (header) return header
  return getCookie(event, 'CF_Authorization') ?? null
}

const COOKIE = 'mtg_edicion'

async function sha256Hex(text: string): Promise<string> {
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(text))
  return [...new Uint8Array(buf)].map(b => b.toString(16).padStart(2, '0')).join('')
}

function sameText(a: string, b: string): boolean {
  if (a.length !== b.length) return false
  let diff = 0
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i)
  return diff === 0
}

// ---------------------------------------------------------------------------
// Perfiles (máximo 5). Cada persona tiene su clave (hash con sal en users).
// La cookie de sesión lleva el id y una firma derivada del hash: si cambia la clave, la sesión vence.
// Todo es público para leer; solo se edita lo propio.

export const MAX_USERS = 5
const SESSION = 'mtg_sesion'
const VIEW = 'mtg_ver'

export interface User { id: number, slug: string, name: string, is_admin: number, pass_hash: string | null }

async function signature(u: { id: number, pass_hash: string | null }) {
  return sha256Hex(`ses:${u.id}:${u.pass_hash ?? ''}`)
}

export async function hashPassword(password: string) {
  const salt = [...crypto.getRandomValues(new Uint8Array(16))].map(b => b.toString(16).padStart(2, '0')).join('')
  return { salt, hash: await sha256Hex(salt + ':' + password) }
}

export async function checkUserPassword(event: H3Event, userId: number, attempt: string): Promise<User | null> {
  const u = await first<any>(event, 'SELECT * FROM users WHERE id = ?', userId)
  if (!u) return null
  // Clave antigua desde el secreto EDIT_PASSWORD del Worker (solo la persona 1)
  const env = u.id === 1 ? envVar(event, 'EDIT_PASSWORD') : ''
  if (env && sameText(attempt, env)) return u
  if (!u.pass_salt || !u.pass_hash) return null
  return sameText(await sha256Hex(u.pass_salt + ':' + attempt), u.pass_hash) ? u : null
}

/** La persona 1 aún sin clave (instalación nueva): la crea la primera vez. */
export async function createFirstPassword(event: H3Event, password: string): Promise<User | null> {
  const u = await first<any>(event, 'SELECT * FROM users WHERE id = 1 AND pass_hash IS NULL')
  if (!u || envVar(event, 'EDIT_PASSWORD')) return null
  const { salt, hash } = await hashPassword(password)
  await run(event, 'UPDATE users SET pass_salt = ?, pass_hash = ? WHERE id = 1 AND pass_hash IS NULL', salt, hash)
  return { ...u, pass_hash: hash }
}

export async function setSession(event: H3Event, u: User | null) {
  deleteCookie(event, COOKIE, { path: '/' })
  if (!u) { deleteCookie(event, SESSION, { path: '/' }); return }
  setCookie(event, SESSION, `${u.id}.${await signature(u)}`, { httpOnly: true, secure: true, sameSite: 'lax', path: '/', maxAge: 60 * 60 * 24 * 365 })
  setCookie(event, VIEW, u.slug, { secure: true, sameSite: 'lax', path: '/', maxAge: 60 * 60 * 24 * 365 })
}

/** Persona que tiene la sesión abierta (puede editar lo suyo), o null. */
export async function currentUser(event: H3Event): Promise<User | null> {
  const ctx = event.context as any
  if (ctx._user !== undefined) return ctx._user
  let user: User | null = null
  const raw = getCookie(event, SESSION)
  if (raw && raw.includes('.')) {
    const [id, sig] = raw.split('.')
    const u = await first<any>(event, 'SELECT id, slug, name, is_admin, pass_hash FROM users WHERE id = ?', Number(id))
    if (u && sig && sameText(sig, await signature(u))) user = u
  }
  // Sesión anterior a los perfiles (clave de edición única): vale como la persona 1.
  if (!user) {
    const legacy = getCookie(event, COOKIE)
    if (legacy) {
      const u = await first<any>(event, 'SELECT id, slug, name, is_admin, pass_hash FROM users WHERE id = 1')
      const env = envVar(event, 'EDIT_PASSWORD')
      const hashes = [u?.pass_hash, env ? await sha256Hex('env:' + env) : null].filter(Boolean) as string[]
      for (const h of hashes) if (u && sameText(legacy, await sha256Hex('cookie:' + h))) user = u
    }
  }
  if (!user && import.meta.dev) user = await first<any>(event, 'SELECT id, slug, name, is_admin, pass_hash FROM users WHERE id = 1')
  ctx._user = user
  return user
}

/** Perfil que se está mirando: ?u=slug, luego la cookie, luego la sesión, luego la persona 1. */
export async function viewUser(event: H3Event): Promise<User> {
  const ctx = event.context as any
  if (ctx._view) return ctx._view
  const q = getQuery(event).u
  const slug = (typeof q === 'string' && q) || getCookie(event, VIEW) || (await currentUser(event))?.slug || ''
  let u = slug ? await first<any>(event, 'SELECT id, slug, name, is_admin, pass_hash FROM users WHERE slug = ?', slug) : null
  if (!u) u = await first<any>(event, 'SELECT id, slug, name, is_admin, pass_hash FROM users ORDER BY id LIMIT 1')
  ctx._view = u
  return u
}

/** Exige sesión. Devuelve la persona que edita. */
export async function requireAdmin(event: H3Event): Promise<User> {
  const u = await currentUser(event)
  if (!u) throw createError({ statusCode: 401, statusMessage: 'Entra a tu perfil para editar (/editar)' })
  return u
}

/** Exige ser la administradora (invitar personas, ajustes y funciones globales). */
export async function requireOwner(event: H3Event): Promise<User> {
  const u = await requireAdmin(event)
  if (!u.is_admin) throw createError({ statusCode: 403, statusMessage: 'Solo la administradora puede hacer esto' })
  return u
}

/** Exige que el mazo sea de quien edita. */
export async function requireDeckOwner(event: H3Event, deckId: number): Promise<User> {
  const u = await requireAdmin(event)
  const d = await first<any>(event, 'SELECT user_id FROM decks WHERE id = ?', deckId)
  if (!d) throw createError({ statusCode: 404, statusMessage: 'Mazo no encontrado' })
  if (d.user_id !== u.id) throw createError({ statusCode: 403, statusMessage: 'Ese mazo es de otro perfil: puedes mirarlo, no editarlo' })
  return u
}
