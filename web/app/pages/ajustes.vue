<script setup lang="ts">
useHead({ title: 'Ajustes' })
const { data: me, refresh } = useMe()
const FIELDS = [
  ['weight_inclusion', 'Peso de la inclusión (a)', 'Cuánto pesa el % de mazos de EDHREC que juegan la carta.'],
  ['weight_synergy', 'Peso de la sinergia (b)', 'Cuánto pesa que la carta sea propia de ese comandante.'],
  ['weight_strategy', 'Peso de la estrategia', 'Cuánto pesa que la carta sirva a la estrategia del mazo.'],
  ['weight_role', 'Bono por cumplir una función', 'Puntos si la carta es ramp, robo, removal, protección…'],
  ['weight_deficit', 'Peso del déficit (g)', 'Cuánto pesa que el mazo esté bajo el promedio en la función de la carta.'],
  ['tier_weight_principal', 'Peso de un mazo Principal', ''],
  ['tier_weight_secundario', 'Peso de un mazo Secundario', ''],
  ['min_gain', 'Ganancia mínima para sugerir', 'Las sugerencias con menos ganancia no se muestran.'],
] as const
const form = reactive<Record<string, number>>({})
watchEffect(() => { for (const [k] of FIELDS) form[k] = (me.value?.settings as any)?.[k] ?? form[k] })
const msg = ref(''), err = ref('')
const { data: prefs, refresh: refreshPrefs } = await useApi('/api/prefs', { default: () => ({ prefs: [] as any[] }) })
async function undo(card: string) {
  msg.value = ''; err.value = ''
  if (!me.value?.admin) return navigateTo({ path: '/editar', query: { volver: '/ajustes' } })
  try { await adminCall('/api/admin/prefs', { method: 'PUT', body: { card, pref: null } }); await refreshPrefs() } catch (e: any) { err.value = e.message }
}
// Perfiles (solo la administradora invita)
const inviteName = ref(''), copied = ref('')
async function invite() {
  msg.value = ''; err.value = ''
  try { const r = await adminCall<any>('/api/admin/users', { body: { name: inviteName.value } }); inviteName.value = ''; await refresh(); copy(r.path) } catch (e: any) { err.value = e.message }
}
async function cancelInvite(id: number) {
  try { await adminCall(`/api/admin/users/${id}`, { method: 'DELETE' }); await refresh() } catch (e: any) { err.value = e.message }
}
function copy(path: string) {
  const url = (import.meta.client ? window.location.origin : '') + path
  navigator.clipboard?.writeText(url).then(() => { copied.value = path }, () => {})
}
async function save() {
  msg.value = ''; err.value = ''
  try { await adminCall('/api/admin/settings', { method: 'PUT', body: { ...form } }); msg.value = 'Guardado. Rige desde el próximo job diario.'; await refresh() } catch (e: any) { err.value = e.message }
}
</script>

<template>
  <main class="wrap" style="max-width: 720px">
    <h1>Ajustes</h1>
    <NuxtLink to="/como-funciona" class="code">Cómo funciona la web →</NuxtLink>
    <section class="card">
      <h2>Perfiles</h2>
      <p class="small muted">Todos los perfiles se pueden mirar; cada persona edita solo lo suyo. Máximo {{ me?.maxUsers }}.</p>
      <table>
        <tbody>
          <tr v-for="u in me?.users" :key="u.id"><td><b>{{ u.name }}</b><span class="small muted"> · {{ u.slug }}</span></td><td class="code muted r">{{ u.id === me?.user?.id ? 'tú' : '' }}</td></tr>
          <tr v-for="p in me?.pending" :key="p.id">
            <td><b>{{ p.name }}</b><span class="small muted"> · invitación pendiente</span></td>
            <td class="r"><button class="btn link code" type="button" @click="copy(p.path)">{{ copied === p.path ? 'Copiado ✓' : 'Copiar enlace' }}</button> <button class="btn link code" type="button" @click="cancelInvite(p.id)">Anular</button></td>
          </tr>
        </tbody>
      </table>
      <form v-if="me?.owner && (me.users.length + me.pending.length) < me.maxUsers" class="row" @submit.prevent="invite">
        <input v-model="inviteName" placeholder="Nombre de la persona" maxlength="40" required>
        <button class="btn primary" type="submit">Invitar</button>
      </form>
      <p v-if="me?.owner" class="small muted">El enlace se copia al invitar: mándaselo tú. Con él crea su clave y entra.</p>
    </section>
    <section class="card">
      <h2>Motor de sugerencias</h2>
      <p class="small muted">Encaje = a × inclusión + b × sinergia + g × déficit. Ganancia = peso del mazo × (encaje de la carta que entra − encaje de la que sale).</p>
      <label v-for="[k, l, h] in FIELDS" :key="k" class="field">{{ l }}
        <input v-model.number="form[k]" type="number" step="0.1" min="0" :disabled="!me?.owner">
        <span v-if="h" class="small">{{ h }}</span>
      </label>
      <button v-if="me?.owner" class="btn primary" type="button" style="align-self: flex-start" @click="save">Guardar</button>
      <p v-else class="small muted">Los cambia la administradora (rigen para todos).</p>
      <p v-if="msg" class="note ok" role="status">{{ msg }}</p>
      <p v-if="err" class="note err" role="alert">{{ err }}</p>
    </section>
    <section class="card">
      <h2>Cartas descartadas («no me gusta»)</h2>
      <p class="small muted">No se sugieren ni aparecen como opción en ningún mazo. Se puede deshacer aquí.</p>
      <p v-if="!prefs.prefs.length" class="small muted">Ninguna por ahora. Se marcan con «No me gusta» en Sugerencias o con ✕ en las opciones de una función.</p>
      <table v-else>
        <tbody>
          <tr v-for="p in prefs.prefs" :key="p.card_name">
            <td><b>{{ p.card_name }}</b><span v-if="p.reason" class="small muted"> · {{ p.reason }}</span></td>
            <td class="num muted">{{ fmtDate(p.created_at) }}</td>
            <td style="text-align: right"><button v-if="me?.admin" type="button" class="btn link code" @click="undo(p.card_name)">Deshacer</button></td>
          </tr>
        </tbody>
      </table>
    </section>
    <section class="card">
      <h2>Último job diario</h2>
      <p v-if="!me?.lastRun" class="small muted">Todavía no ha corrido.</p>
      <template v-else>
        <p :class="me.lastRun.ok ? 'note ok' : 'note err'">{{ me.lastRun.ok ? 'Terminó bien' : 'Terminó con errores' }} · {{ fmtDate(me.lastRun.started_at) }}</p>
        <pre class="log">{{ me.lastRun.log }}</pre>
      </template>
    </section>
  </main>
</template>

<style scoped>
.log { white-space: pre-wrap; font: 13px/1.55 var(--code); max-height: 320px; overflow: auto; background: #141414; color: #C6F432; padding: 12px 14px; margin: 0; }
</style>
