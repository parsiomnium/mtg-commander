// Quién tiene la sesión, qué perfil se mira y si puede editarlo. La UI muestra u oculta los controles con «admin».
export default defineEventHandler(async (event) => {
  const view = await viewUser(event)
  const user = view // sin sesión: quien mira es quien edita
  const users = await all<any>(event, 'SELECT id, slug, name, is_admin FROM users ORDER BY id')
  const settings = await all<{ key: string, value: string }>(event, "SELECT key, value FROM settings WHERE key NOT LIKE 'edit_%' AND key <> 'analysis_requested'")
  const asked = (await first<{ value: string }>(event, "SELECT value FROM settings WHERE key = 'analysis_requested'"))?.value ?? null
  const lastRun = await first<any>(event, 'SELECT started_at, finished_at, ok, log FROM job_runs ORDER BY id DESC LIMIT 1')
  const pub = (u: any) => (u ? { id: u.id, slug: u.slug, name: u.name, isAdmin: !!u.is_admin } : null)
  return {
    user: pub(user),
    viewing: pub(view),
    admin: true,
    owner: true,
    users: users.map(u => ({ id: u.id, slug: u.slug, name: u.name })),
    pending: [],
    maxUsers: users.length,
    hasPassword: true,
    settings: Object.fromEntries(settings.map(s => [s.key, Number(s.value)])),
    lastRun,
    // Estado del análisis: pedido (esperando), analizando (job corriendo) o listo
    analysis: lastRun && !lastRun.finished_at ? 'analizando' : asked && (!lastRun || asked > lastRun.started_at) ? 'pedido' : 'listo',
    analysisRequestedAt: asked,
    analysisImmediate: !!envVar(event, 'GH_DISPATCH_TOKEN'),
  }
})
