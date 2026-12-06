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

// La clave se crea en la primera visita a /editar y se guarda como hash con sal en la tabla settings.
// También puede venir del secreto EDIT_PASSWORD del Worker (tiene prioridad).
async function storedHash(event: H3Event): Promise<{ salt: string, hash: string } | null> {
  const pass = envVar(event, 'EDIT_PASSWORD')
  if (pass) return { salt: 'env', hash: await sha256Hex('env:' + pass) }
  const rows = await all<{ key: string, value: string }>(event, "SELECT key, value FROM settings WHERE key IN ('edit_salt', 'edit_hash')")
  const m = Object.fromEntries(rows.map(r => [r.key, r.value]))
  return m.edit_salt && m.edit_hash ? { salt: m.edit_salt, hash: m.edit_hash } : null
}

export async function hasPassword(event: H3Event): Promise<boolean> {
  return (await storedHash(event)) !== null
}

/** Valor de la cookie de edición (derivado del hash; la clave nunca viaja en la cookie). */
export async function passwordToken(event: H3Event): Promise<string | null> {
  const h = await storedHash(event)
  return h ? sha256Hex('cookie:' + h.hash) : null
}

export async function checkPassword(event: H3Event, attempt: string): Promise<boolean> {
  const h = await storedHash(event)
  return !!h && sameText(await sha256Hex(h.salt + ':' + attempt), h.hash)
}

/** Crea la clave solo si todavía no existe ninguna. */
export async function createPassword(event: H3Event, password: string): Promise<boolean> {
  if (await hasPassword(event)) return false
  const salt = [...crypto.getRandomValues(new Uint8Array(16))].map(b => b.toString(16).padStart(2, '0')).join('')
  const hash = await sha256Hex(salt + ':' + password)
  await batch(event, [
    { sql: "INSERT INTO settings (key, value) VALUES ('edit_salt', ?) ON CONFLICT(key) DO NOTHING", params: [salt] },
    { sql: "INSERT INTO settings (key, value) VALUES ('edit_hash', ?) ON CONFLICT(key) DO NOTHING", params: [hash] },
  ])
  return true
}

export function setEditCookie(event: H3Event, token: string | null) {
  if (token === null) deleteCookie(event, COOKIE, { path: '/' })
  else setCookie(event, COOKIE, token, { httpOnly: true, secure: true, sameSite: 'lax', path: '/', maxAge: 60 * 60 * 24 * 365 })
}

/** Devuelve quién edita: la sesión de Access o la clave de edición; si no hay ninguna válida, null. */
export async function accessEmail(event: H3Event): Promise<string | null> {
  const expected = await passwordToken(event)
  const got = getCookie(event, COOKIE)
  if (expected && got && sameText(got, expected)) return 'clave de edición'
  const team = envVar(event, 'ACCESS_TEAM_DOMAIN')
  const aud = envVar(event, 'ACCESS_AUD')
  const allowed = envVar(event, 'ALLOWED_EMAIL').toLowerCase()
  if (!team || !aud || !allowed) {
    // Sin Access ni clave configurados solo se permite editar en desarrollo local.
    return import.meta.dev && !expected ? 'dev@local' : null
  }
  const token = readToken(event)
  if (!token) return null
  const [h, p, s] = token.split('.')
  if (!h || !p || !s) return null
  try {
    const header = b64urlJson(h), payload = b64urlJson(p)
    const jwk = (await accessKeys(team)).find(k => k.kid === header.kid)
    if (!jwk) return null
    const key = await crypto.subtle.importKey('jwk', jwk as JsonWebKey, { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['verify'])
    const ok = await crypto.subtle.verify('RSASSA-PKCS1-v1_5', key, b64urlToBytes(s), new TextEncoder().encode(`${h}.${p}`))
    if (!ok) return null
    const auds: string[] = Array.isArray(payload.aud) ? payload.aud : [payload.aud]
    if (!auds.includes(aud)) return null
    if (payload.iss !== `https://${team}`) return null
    if (typeof payload.exp !== 'number' || payload.exp * 1000 < Date.now()) return null
    const email = String(payload.email ?? '').toLowerCase()
    return email === allowed ? email : null
  } catch {
    return null
  }
}

export async function requireAdmin(event: H3Event): Promise<string> {
  const email = await accessEmail(event)
  if (!email) throw createError({ statusCode: 401, statusMessage: 'Entra con tu clave para editar (/editar)' })
  return email
}
