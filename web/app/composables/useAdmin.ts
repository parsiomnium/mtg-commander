// Sesión por perfil y llamadas de escritura con mensajes claros.
export interface Profile { id: number, slug: string, name: string }
export function useMe() {
  return useFetch('/api/me', {
    key: 'me',
    default: () => ({
      user: null as (Profile & { isAdmin: boolean }) | null, viewing: null as (Profile & { isAdmin: boolean }) | null,
      admin: false, owner: false, users: [] as Profile[], pending: [] as { id: number, name: string, path: string }[],
      maxUsers: 5, hasPassword: true, settings: {} as Record<string, number>, lastRun: null as any,
      analysis: 'listo' as 'listo' | 'pedido' | 'analizando', analysisRequestedAt: null as string | null,
    }),
  })
}

/** Cambia el perfil que se está mirando (todo es público) y recarga los datos. */
export function viewProfile(slug: string) {
  if (import.meta.client) {
    document.cookie = `mtg_ver=${encodeURIComponent(slug)}; path=/; max-age=31536000; samesite=lax; secure`
    window.location.href = '/'
  }
}

export async function adminCall<T = any>(url: string, opts: { method?: 'POST' | 'PUT' | 'PATCH' | 'DELETE', body?: unknown } = {}): Promise<T> {
  try {
    return await $fetch<T>(url, { method: opts.method ?? 'POST', body: opts.body as any })
  } catch (e: any) {
    const status = e?.response?.status ?? e?.statusCode
    if (status === 401) throw new Error('Para editar, entra primero a tu perfil.')
    throw new Error(e?.data?.statusMessage || e?.statusMessage || e?.message || 'Algo falló')
  }
}
