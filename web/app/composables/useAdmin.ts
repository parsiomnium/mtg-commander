// Sesión de edición (Cloudflare Access) y llamadas de escritura con mensajes claros.
export function useMe() {
  return useFetch('/api/me', { key: 'me', default: () => ({ admin: false, email: null, hasPassword: true, settings: {}, lastRun: null }) })
}

export async function adminCall<T = any>(url: string, opts: { method?: 'POST' | 'PUT' | 'PATCH' | 'DELETE', body?: unknown } = {}): Promise<T> {
  try {
    return await $fetch<T>(url, { method: opts.method ?? 'POST', body: opts.body as any })
  } catch (e: any) {
    const status = e?.response?.status ?? e?.statusCode
    if (status === 401 || status === 403) throw new Error('Para editar, entra primero desde “Entrar para editar”.')
    throw new Error(e?.data?.statusMessage || e?.statusMessage || e?.message || 'Algo falló')
  }
}
