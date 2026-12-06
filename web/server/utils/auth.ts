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

/** Valor de la cookie de edición derivado de la clave (la clave nunca viaja en la cookie). */
export async function passwordToken(event: H3Event): Promise<string | null> {
  const pass = envVar(event, 'EDIT_PASSWORD')
  return pass ? sha256Hex('mtg-commander:' + pass) : null
}

export async function checkPassword(event: H3Event, attempt: string): Promise<boolean> {
  const pass = envVar(event, 'EDIT_PASSWORD')
  return !!pass && sameText(await sha256Hex(attempt), await sha256Hex(pass))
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
