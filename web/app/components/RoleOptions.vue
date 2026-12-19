<script setup lang="ts">
// Panel que se abre al tocar una función del mazo: cartas candidatas con esa función y tus cartas actuales.
// Solo datos (EDHREC general, estrategias elegidas, si la tienes, precio). La decisión es de ella.
const props = defineProps<{ deckId: number | string, role: string, label: string, commander: string, canEdit?: boolean }>()
const { data: me } = useMe()
const route = useRoute()
const { data, pending, error, refresh } = await useApi(() => `/api/decks/${props.deckId}/options`, {
  query: { role: computed(() => props.role) }, key: `opts-${props.deckId}-${props.role}`, server: false,
  default: () => ({ role: '', themes: [] as { theme: string, name: string }[], options: [] as any[], collection: [] as any[], mine: [] as any[] }),
})
const sortKey = ref<string>('best')
const sortDir = ref(-1)
function sortBy(k: string) { if (sortKey.value === k) sortDir.value *= -1; else { sortKey.value = k; sortDir.value = k === 'clp' ? 1 : -1 } }
const val = (o: any, k: string) => (k === 'best' ? Math.max(o.inclusion ?? 0, ...Object.values<number | null>(o.themes ?? {}).map(v => v ?? 0))
  : k.startsWith('t:') ? (o.themes?.[k.slice(2)] ?? -1) : (o[k] ?? (k === 'clp' ? 1e12 : -1)))
const tab = ref<'coleccion' | 'comprar'>('coleccion')
const source = computed<any[]>(() => (tab.value === 'coleccion' ? data.value.collection ?? [] : data.value.options))
const rows = computed(() => sortKey.value === 'best' && tab.value === 'coleccion' ? source.value
  : [...source.value].sort((a, b) => (val(a, sortKey.value) - val(b, sortKey.value)) * sortDir.value))
const arrow = (k: string) => (sortKey.value === k ? (sortDir.value > 0 ? ' ↑' : ' ↓') : '')
const short = computed(() => props.commander.split(',')[0])
const { open: openView } = useCardView()
const view = (o: any) => openView({ ...o, deckId: Number(props.deckId) }, rows.value.map((r: any) => ({ ...r, deckId: Number(props.deckId) })))
const err = ref('')
async function dislike(name: string) {
  if (!props.canEdit) return me.value?.user ? undefined : navigateTo({ path: '/editar', query: { volver: route.fullPath } })
  err.value = ''
  try { await adminCall('/api/admin/prefs', { method: 'PUT', body: { card: name, pref: 'no_me_gusta' } }); await refresh() } catch (e: any) { err.value = e.message }
}
// Traer una carta propia al mazo: libre o desde otro mazo (ese queda con el espacio libre); elige qué sale.
const bring = ref<any>(null), bringFrom = ref<number | null>(null), bringOut = ref(''), outNames = ref<string[]>([]), bringBusy = ref(false), okMsg = ref('')
async function startBring(o: any) {
  if (!props.canEdit) return navigateTo({ path: '/editar', query: { volver: route.fullPath } })
  bring.value = o; bringOut.value = ''; okMsg.value = ''; err.value = ''
  bringFrom.value = o.free ? null : (o.deckIds?.[0] ?? null)
  if (!outNames.value.length) { try { outNames.value = (await $fetch<any>(`/api/decks/${props.deckId}/names`)).names } catch { outNames.value = [] } }
}
async function confirmBring() {
  bringBusy.value = true; err.value = ''
  try {
    const r = await adminCall<any>(`/api/admin/decks/${props.deckId}/move-in`, { body: { card: bring.value.name, fromDeckId: bringFrom.value, out: bringOut.value || null, reason: `Para ${props.label.toLowerCase()}` } })
    okMsg.value = `${r.done.join(' · ')}. Haz el mismo cambio con las cartas físicas.`
    bring.value = null; outNames.value = []
    await refresh()
  } catch (e: any) { err.value = e.message } finally { bringBusy.value = false }
}
const owned = (o: any) => [o.free ? `${o.free} libre` : '', ...o.decks.map((d: string) => `en ${d}`)].filter(Boolean).join(' · ')
</script>

<template>
  <div class="ro">
    <p v-if="pending" class="code muted">Cargando opciones…</p>
    <p v-else-if="error" class="note err">No se pudieron cargar las opciones.</p>
    <template v-else>
      <nav class="otabs" aria-label="Origen de las opciones">
        <button type="button" :class="{ on: tab === 'coleccion' }" @click="tab = 'coleccion'">En tu colección · {{ data.collection?.length ?? 0 }}</button>
        <button type="button" :class="{ on: tab === 'comprar' }" @click="tab = 'comprar'">Para comprar · {{ data.options.length }}</button>
        <span class="code muted small hide-sm" style="margin-left: auto">Toca un encabezado para ordenar</span>
      </nav>
      <p v-if="okMsg" class="note ok small" role="status">{{ okMsg }}</p>
      <p v-if="err" class="note err">{{ err }}</p>
      <p v-if="tab === 'coleccion'" class="small muted">Cartas de {{ label.toLowerCase() }} que ya tienes, con los colores del mazo: primero las libres, luego las que están en otros mazos.</p>
      <p v-if="!rows.length" class="small muted">{{ tab === 'coleccion' ? `No hay cartas de ${label.toLowerCase()} en la colección que calcen con el mazo.` : `No hay cartas de ${label.toLowerCase()} para comprar en los datos de EDHREC de este comandante.` }}</p>
      <div v-else class="scroll">
        <table class="otable">
          <thead>
            <tr>
              <th class="w-img" /><th>Carta</th>
              <th class="r"><button type="button" class="sort" @click="sortBy('inclusion')">{{ short }} %{{ arrow('inclusion') }}</button></th>
              <th v-for="t in data.themes" :key="t.theme" class="r hide-sm"><button type="button" class="sort" @click="sortBy('t:' + t.theme)">{{ t.name }} %{{ arrow('t:' + t.theme) }}</button></th>
              <th class="r hide-sm"><button type="button" class="sort" @click="sortBy('synergy')">Sinergia{{ arrow('synergy') }}</button></th>
              <th>{{ tab === 'coleccion' ? 'Dónde está' : 'En la colección' }}</th>
              <th class="r"><button type="button" class="sort" @click="sortBy('clp')">Precio{{ arrow('clp') }}</button></th>
              <th class="w-x" />
            </tr>
          </thead>
          <tbody>
            <tr v-for="o in rows" :key="o.name" :class="{ dimrow: tab === 'comprar' && synergyLevel(o.synergy) <= 1 }">
              <td><button v-if="o.oracleId" type="button" class="thumb" :aria-label="`Ver ${o.name}`" @click="view(o)"><img :src="`/img/small/${o.oracleId}`" alt="" loading="lazy" width="36" height="50"></button></td>
              <td><button type="button" class="cname" @click="view(o)">{{ o.name }}</button></td>
              <td class="num r">{{ o.inclusion == null ? '—' : fmtPct(o.inclusion) }}</td>
              <td v-for="t in data.themes" :key="t.theme" class="num r hide-sm">{{ o.themes[t.theme] == null ? '—' : fmtPct(o.themes[t.theme]) }}</td>
              <td class="r hide-sm"><SynergyChip :value="o.synergy" /></td>
              <td class="small"><span v-if="owned(o)" style="color: var(--gd)">{{ owned(o) }}</span><span v-else-if="o.removedFrom" class="muted">la sacaste de {{ o.removedFrom }}</span><span v-else class="muted">—</span></td>
              <td class="num r">{{ fmtClp(o.clp) }}</td>
              <td class="r">
                <button v-if="tab === 'coleccion'" type="button" class="btn small nowrap" @click="startBring(o)">{{ o.free ? 'Usar acá' : 'Mover acá' }}</button>
                <button v-else-if="canEdit || !me?.user" type="button" class="x code" title="No me gusta: no volver a mostrarla en ningún mazo" @click="dislike(o.name)">✕</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-if="tab === 'comprar'" class="small muted">✕ = no me gusta: no vuelve a aparecer en ningún mazo (se deshace en Ajustes).</p>

      <div v-if="bring" class="bbg" @click="bring = null">
        <div class="bbox" role="dialog" aria-modal="true" :aria-label="`Traer ${bring.name}`" @click.stop>
          <b>{{ bring.free ? 'Usar' : 'Mover' }} {{ bring.name }}</b>
          <label class="small">Viene de
            <select v-model="bringFrom">
              <option v-if="bring.free" :value="null">Copia libre</option>
              <option v-for="(d, i) in bring.decks" :key="d" :value="bring.deckIds?.[i]">{{ d }} (queda con un espacio libre)</option>
            </select>
          </label>
          <label class="small">Sale del mazo
            <select v-model="bringOut"><option value="">Ninguna por ahora (queda con una carta de más)</option><option v-for="n in outNames" :key="n" :value="n">{{ n }}</option></select>
          </label>
          <p v-if="data.mine.length" class="small muted">De {{ label.toLowerCase() }}, la menos jugada del mazo es {{ data.mine[0].name }}.</p>
          <div class="row" style="gap: 8px">
            <button type="button" class="btn primary small" :disabled="bringBusy" @click="confirmBring">{{ bringBusy ? 'Guardando…' : 'Confirmar' }}</button>
            <button type="button" class="btn small" @click="bring = null">Cancelar</button>
          </div>
        </div>
      </div>

      <template v-if="data.mine.length">
        <p class="code" style="margin-top: 10px">Cartas del mazo de {{ label }} · de menos a más jugada con {{ short }}</p>
        <div class="scroll">
          <table class="otable">
            <thead><tr><th>Carta</th><th class="r">{{ short }} %</th><th v-for="t in data.themes" :key="t.theme" class="r">{{ t.name }} %</th><th class="r">Sinergia</th></tr></thead>
            <tbody>
              <tr v-for="o in data.mine" :key="o.name">
                <td><button type="button" class="cname" @click="openView(o, data.mine)">{{ o.name }}</button></td>
                <td class="num r">{{ o.inclusion == null ? '—' : fmtPct(o.inclusion) }}</td>
                <td v-for="t in data.themes" :key="t.theme" class="num r">{{ o.themes[t.theme] == null ? '—' : fmtPct(o.themes[t.theme]) }}</td>
                <td class="r"><SynergyChip :value="o.synergy" /></td>
              </tr>
            </tbody>
          </table>
        </div>
      </template>
    </template>
  </div>
</template>

<style scoped>
.ro { display: flex; flex-direction: column; gap: 8px; padding: 12px 0 16px 12px; border-left: 3px solid var(--d-accent); margin: 4px 0 8px; }
.otable td { padding-top: 6px; padding-bottom: 6px; }
.w-img { width: 44px; }
.w-x { width: 32px; }
.thumb { padding: 0; border: 0; background: none; cursor: pointer; display: block; }
.thumb img { width: 36px; height: 50px; object-fit: cover; border-radius: 2px; display: block; }
.cname { padding: 0; border: 0; background: none; cursor: pointer; font: inherit; font-weight: 600; text-align: left; color: var(--ink); }
.cname:hover { color: var(--ac); }
.sort { background: none; border: 0; padding: 0; cursor: pointer; font: inherit; color: inherit; text-transform: inherit; letter-spacing: inherit; }
.x { background: none; border: 1px solid var(--ln); width: 28px; height: 28px; cursor: pointer; color: var(--mu); }
.x:hover { color: var(--rd); border-color: var(--rd); }
.detail td { border-bottom: 1px solid var(--ln); }
.drow { display: grid; grid-template-columns: 200px minmax(0, 1fr); gap: 16px; align-items: start; }
.drow img { width: 200px; height: auto; border-radius: 8px; }
.r { text-align: right; }
.dimrow { opacity: .5; }
.dimrow:hover { opacity: 1; }
@media (max-width: 600px) { .drow { grid-template-columns: 1fr; } }
.otabs { display: flex; gap: 18px; align-items: baseline; border-bottom: 1px solid var(--ln); flex-wrap: wrap; }
.otabs button { background: none; border: 0; border-bottom: 3px solid transparent; padding: 6px 0; cursor: pointer; font: 700 12px var(--code); text-transform: uppercase; letter-spacing: .05em; color: var(--mu); }
.otabs button.on { color: var(--ink); border-bottom-color: var(--ink); }
.nowrap { white-space: nowrap; }
.bbg { position: fixed; inset: 0; background: rgba(20,20,20,.35); z-index: 60; display: grid; place-items: center; padding: 16px; }
.bbox { background: var(--bg); border: 1px solid var(--ink); padding: 16px; width: min(440px, 100%); display: flex; flex-direction: column; gap: 10px; }
.bbox label { display: flex; flex-direction: column; gap: 4px; }
.bbox select { min-height: 38px; max-width: 100%; }
</style>
