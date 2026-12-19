import type { H3Event } from 'h3'

// Sin contraseña (19-12-2026): hay dos perfiles (Jaz y Kshu), cualquiera puede mirar y editar los dos,
// y comparten la colección, las compras y las preferencias de cartas (siempre las de la persona 1).
// El perfil que se mira se elige con ?u=slug o con la cookie `mtg_ver`.

export const MAX_USERS = 2
/** Dueña de los datos compartidos: copias libres, compras, preferencias, historial y lotes de la colección. */
export const COL = 1
const VIEW = 'mtg_ver'

export interface User { id: number, slug: string, name: string, is_admin: number, pass_hash: string | null }

const COLS = 'id, slug, name, is_admin, pass_hash'

/** Perfil que se está mirando: ?u=slug, luego la cookie, luego la persona 1. */
export async function viewUser(event: H3Event): Promise<User> {
  const ctx = event.context as any
  if (ctx._view) return ctx._view
  const q = getQuery(event).u
  const slug = (typeof q === 'string' && q) || getCookie(event, VIEW) || ''
  let u = slug ? await first<any>(event, `SELECT ${COLS} FROM users WHERE slug = ?`, slug) : null
  if (!u) u = await first<any>(event, `SELECT ${COLS} FROM users ORDER BY id LIMIT 1`)
  ctx._view = u
  return u
}

/** Quien edita = el perfil que se mira (no hay sesión). */
export async function currentUser(event: H3Event): Promise<User | null> {
  return viewUser(event)
}

export async function requireAdmin(event: H3Event): Promise<User> {
  return viewUser(event)
}

export async function requireOwner(event: H3Event): Promise<User> {
  return viewUser(event)
}

/** El mazo debe existir; devuelve a su dueña (se puede editar el mazo de cualquiera de los dos perfiles). */
export async function requireDeckOwner(event: H3Event, deckId: number): Promise<User> {
  const d = await first<any>(event, `SELECT u.${COLS.split(', ').join(', u.')} FROM decks d JOIN users u ON u.id = d.user_id WHERE d.id = ?`, deckId)
  if (!d) throw createError({ statusCode: 404, statusMessage: 'Mazo no encontrado' })
  return d
}
