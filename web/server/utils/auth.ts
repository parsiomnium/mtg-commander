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

/** Devuelve el correo si la sesión de Access es válida; si no, null. */
export async function accessEmail(event: H3Event): Promise<string | null> {
  const team = envVar(event, 'ACCESS_TEAM_DOMAIN')
  const aud = envVar(event, 'ACCESS_AUD')
  const allowed = envVar(event, 'ALLOWED_EMAIL').toLowerCase()
  if (!team || !aud || !allowed) {
    // Sin Access configurado solo se permite editar en desarrollo local.
    return import.meta.dev ? 'dev@local' : null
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
  if (!email) throw createError({ statusCode: 401, statusMessage: 'Entra con tu cuenta para editar (/editar)' })
  return email
}
