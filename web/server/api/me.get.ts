// ¿La sesión actual puede editar? La UI lo usa para mostrar u ocultar los controles.
export default defineEventHandler(async (event) => {
  const email = await accessEmail(event)
  const settings = await all<{ key: string, value: string }>(event, "SELECT key, value FROM settings WHERE key NOT LIKE 'edit_%'")
  const lastRun = await first<any>(event, 'SELECT started_at, finished_at, ok, log FROM job_runs ORDER BY id DESC LIMIT 1')
  return { admin: !!email, email, hasPassword: await hasPassword(event), settings: Object.fromEntries(settings.map(s => [s.key, Number(s.value)])), lastRun }
})
