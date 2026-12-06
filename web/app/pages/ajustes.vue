<script setup lang="ts">
useHead({ title: 'Ajustes' })
const { data: me, refresh } = useMe()
const FIELDS = [
  ['weight_inclusion', 'Peso de la inclusión (a)', 'Cuánto pesa el % de mazos de EDHREC que juegan la carta.'],
  ['weight_synergy', 'Peso de la sinergia (b)', 'Cuánto pesa que la carta sea propia de ese comandante.'],
  ['weight_deficit', 'Peso del déficit (g)', 'Cuánto pesa que el mazo esté bajo el promedio en la función de la carta.'],
  ['tier_weight_principal', 'Peso de un mazo Principal', ''],
  ['tier_weight_secundario', 'Peso de un mazo Secundario', ''],
  ['min_gain', 'Ganancia mínima para sugerir', 'Las sugerencias con menos ganancia no se muestran.'],
] as const
const form = reactive<Record<string, number>>({})
watchEffect(() => { for (const [k] of FIELDS) form[k] = (me.value?.settings as any)?.[k] ?? form[k] })
const msg = ref(''), err = ref('')
const { data: prefs, refresh: refreshPrefs } = await useFetch('/api/prefs', { default: () => ({ prefs: [] as any[] }) })
async function undo(card: string) {
  msg.value = ''; err.value = ''
  if (!me.value?.admin) return navigateTo({ path: '/editar', query: { volver: '/ajustes' } })
  try { await adminCall('/api/admin/prefs', { method: 'PUT', body: { card, pref: null } }); await refreshPrefs() } catch (e: any) { err.value = e.message }
}
async function save() {
  msg.value = ''; err.value = ''
  try { await adminCall('/api/admin/settings', { method: 'PUT', body: { ...form } }); msg.value = 'Guardado. Rige desde el próximo job diario.'; await refresh() } catch (e: any) { err.value = e.message }
}
</script>

<template>
  <main class="wrap" style="max-width: 720px">
    <h1>Ajustes</h1>
    <section class="card">
      <h2>Motor de sugerencias</h2>
      <p class="small muted">Encaje = a × inclusión + b × sinergia + g × déficit. Ganancia = peso del mazo × (encaje de la carta que entra − encaje de la que sale).</p>
      <label v-for="[k, l, h] in FIELDS" :key="k" class="field">{{ l }}
        <input v-model.number="form[k]" type="number" step="0.1" min="0" :disabled="!me?.admin">
        <span v-if="h" class="small">{{ h }}</span>
      </label>
      <button v-if="me?.admin" class="btn primary" type="button" style="align-self: flex-start" @click="save">Guardar</button>
      <p v-else class="small muted"><a href="/editar">Entra para editar</a> para cambiar estos valores.</p>
      <p v-if="msg" class="note ok" role="status">{{ msg }}</p>
      <p v-if="err" class="note err" role="alert">{{ err }}</p>
    </section>
    <section class="card">
      <h2>Cartas que no te gustan</h2>
      <p class="small muted">No se sugieren ni aparecen como opción en ningún mazo. Si te arrepientes, deshazlo aquí.</p>
      <p v-if="!prefs.prefs.length" class="small muted">Ninguna por ahora. Se marcan con «No me gusta» en Sugerencias o con ✕ en las opciones de una función.</p>
      <table v-else>
        <tbody>
          <tr v-for="p in prefs.prefs" :key="p.card_name">
            <td><b>{{ p.card_name }}</b><span v-if="p.reason" class="small muted"> · {{ p.reason }}</span></td>
            <td class="num muted">{{ fmtDate(p.created_at) }}</td>
            <td style="text-align: right"><button type="button" class="btn link code" @click="undo(p.card_name)">Deshacer</button></td>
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
