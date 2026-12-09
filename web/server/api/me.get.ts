// Quién tiene la sesión, qué perfil se mira y si puede editarlo. La UI muestra u oculta los controles con «admin».
export default defineEventHandler(async (event) => {
  const user = await currentUser(event)
  const view = await viewUser(event)
  const users = await all<any>(event, 'SELECT id, slug, name, is_admin, pass_hash IS NOT NULL AS active FROM users ORDER BY id')
  const env = !!envVar(event, 'EDIT_PASSWORD')
  const settings = await all<{ key: string, value: string }>(event, "SELECT key, value FROM settings WHERE key NOT LIKE 'edit_%' AND key <> 'analysis_requested'")
  const asked = (await first<{ value: string }>(event, "SELECT value FROM settings WHERE key = 'analysis_requested'"))?.value ?? null
  const lastRun = await first<any>(event, 'SELECT started_at, finished_at, ok, log FROM job_runs ORDER BY id DESC LIMIT 1')
  const pub = (u: any) => (u ? { id: u.id, slug: u.slug, name: u.name, isAdmin: !!u.is_admin } : null)
  return {
    user: pub(user),
    viewing: pub(view),
    // Puede editar lo que está mirando solo si es su propio perfil
    admin: !!user && user.id === view.id,
    owner: !!user?.is_admin,
    // Perfiles activos (la persona 1 siempre aparece, aunque aún no cree su clave)
    users: users.filter(u => u.active || u.id === 1).map(u => ({ id: u.id, slug: u.slug, name: u.name })),
    pending: user?.is_admin ? (await all<any>(event, 'SELECT id, name, invite_token FROM users WHERE pass_hash IS NULL AND id <> 1')).map(u => ({ id: u.id, name: u.name, path: `/invitacion?t=${u.invite_token}` })) : [],
    maxUsers: MAX_USERS,
    // Instalación nueva: la persona 1 todavía no crea su clave
    hasPassword: env || !!users.find(u => u.id === 1)?.active,
    settings: Object.fromEntries(settings.map(s => [s.key, Number(s.value)])),
    lastRun,
    // Estado del análisis: pedido (esperando), analizando (job corriendo) o listo
    analysis: lastRun && !lastRun.finished_at ? 'analizando' : asked && (!lastRun || asked > lastRun.started_at) ? 'pedido' : 'listo',
    analysisRequestedAt: asked,
    analysisImmediate: !!envVar(event, 'GH_DISPATCH_TOKEN'),
  }
})
