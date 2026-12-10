<script setup lang="ts">
// Panel que se abre al tocar una función del mazo: cartas candidatas con esa función y tus cartas actuales.
// Solo datos (EDHREC general, estrategias elegidas, si la tienes, precio). La decisión es de ella.
const props = defineProps<{ deckId: number | string, role: string, label: string, commander: string, canEdit?: boolean }>()
const { data: me } = useMe()
const route = useRoute()
const { data, pending, error, refresh } = await useApi(() => `/api/decks/${props.deckId}/options`, {
  query: { role: computed(() => props.role) }, key: `opts-${props.deckId}-${props.role}`, server: false,
  default: () => ({ role: '', themes: [] as { theme: string, name: string }[], options: [] as any[], mine: [] as any[] }),
})
const sortKey = ref<string>('best')
const sortDir = ref(-1)
function sortBy(k: string) { if (sortKey.value === k) sortDir.value *= -1; else { sortKey.value = k; sortDir.value = k === 'clp' ? 1 : -1 } }
const val = (o: any, k: string) => (k === 'best' ? Math.max(o.inclusion ?? 0, ...Object.values<number | null>(o.themes ?? {}).map(v => v ?? 0))
  : k.startsWith('t:') ? (o.themes?.[k.slice(2)] ?? -1) : (o[k] ?? (k === 'clp' ? 1e12 : -1)))
const rows = computed(() => [...data.value.options].sort((a, b) => (val(a, sortKey.value) - val(b, sortKey.value)) * sortDir.value))
const arrow = (k: string) => (sortKey.value === k ? (sortDir.value > 0 ? ' ↑' : ' ↓') : '')
const short = computed(() => props.commander.split(',')[0])
const open = ref<string | null>(null)
const err = ref('')
async function dislike(name: string) {
  if (!props.canEdit) return me.value?.user ? undefined : navigateTo({ path: '/editar', query: { volver: route.fullPath } })
  err.value = ''
  try { await adminCall('/api/admin/prefs', { method: 'PUT', body: { card: name, pref: 'no_me_gusta' } }); await refresh() } catch (e: any) { err.value = e.message }
}
const owned = (o: any) => [o.free ? `${o.free} libre` : '', ...o.decks.map((d: string) => `en ${d}`)].filter(Boolean).join(' · ')
</script>

<template>
  <div class="ro">
    <p v-if="pending" class="code muted">Cargando opciones…</p>
    <p v-else-if="error" class="note err">No se pudieron cargar las opciones.</p>
    <template v-else>
      <div class="between">
        <p class="code">Opciones de {{ label }} que no están en el mazo · {{ data.options.length }}</p>
        <p class="code muted">Toca un encabezado para ordenar</p>
      </div>
      <p v-if="err" class="note err">{{ err }}</p>
      <p v-if="!data.options.length" class="small muted">No hay cartas de {{ label.toLowerCase() }} en los datos de EDHREC para este comandante (o el mazo ya las tiene todas).</p>
      <div v-else class="scroll">
        <table class="otable">
          <thead>
            <tr>
              <th class="w-img" /><th>Carta</th>
              <th class="r"><button type="button" class="sort" @click="sortBy('inclusion')">{{ short }} %{{ arrow('inclusion') }}</button></th>
              <th v-for="t in data.themes" :key="t.theme" class="r"><button type="button" class="sort" @click="sortBy('t:' + t.theme)">{{ t.name }} %{{ arrow('t:' + t.theme) }}</button></th>
              <th class="r hide-sm"><button type="button" class="sort" @click="sortBy('synergy')">Sinergia{{ arrow('synergy') }}</button></th>
              <th>En la colección</th>
              <th class="r"><button type="button" class="sort" @click="sortBy('clp')">Precio{{ arrow('clp') }}</button></th>
              <th class="w-x" />
            </tr>
          </thead>
          <tbody>
            <template v-for="o in rows" :key="o.name">
              <tr :class="{ dimrow: synergyLevel(o.synergy) <= 1 }">
                <td><button v-if="o.oracleId" type="button" class="thumb" :aria-label="`Ver ${o.name}`" @click="open = open === o.name ? null : o.name"><img :src="`/img/small/${o.oracleId}`" alt="" loading="lazy" width="36" height="50"></button></td>
                <td><button type="button" class="cname" @click="open = open === o.name ? null : o.name">{{ o.name }}</button></td>
                <td class="num r">{{ o.inclusion == null ? '—' : fmtPct(o.inclusion) }}</td>
                <td v-for="t in data.themes" :key="t.theme" class="num r">{{ o.themes[t.theme] == null ? '—' : fmtPct(o.themes[t.theme]) }}</td>
                <td class="r hide-sm"><SynergyChip :value="o.synergy" /></td>
                <td class="small"><span v-if="owned(o)" style="color: var(--gd)">{{ owned(o) }}</span><span v-else-if="o.removedFrom" class="muted">la sacaste de {{ o.removedFrom }}</span><span v-else class="muted">—</span></td>
                <td class="num r">{{ fmtClp(o.clp) }}</td>
                <td><button v-if="canEdit || !me?.user" type="button" class="x code" title="No me gusta: no volver a mostrarla en ningún mazo" @click="dislike(o.name)">✕</button></td>
              </tr>
              <tr v-if="open === o.name" class="detail">
                <td />
                <td :colspan="6 + data.themes.length">
                  <div class="drow">
                    <img v-if="o.oracleId" :src="`/img/normal/${o.oracleId}`" :alt="o.name" loading="lazy" width="200" height="279">
                    <div class="stack" style="gap: 6px"><b>{{ o.name }}</b><span class="small muted">{{ o.type }}</span><p class="small" style="white-space: pre-wrap">{{ o.text }}</p></div>
                  </div>
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
      <p class="small muted">✕ = no me gusta: no vuelve a aparecer en ningún mazo (se deshace en Ajustes).</p>

      <template v-if="data.mine.length">
        <p class="code" style="margin-top: 10px">Cartas del mazo de {{ label }} · de menos a más jugada con {{ short }}</p>
        <div class="scroll">
          <table class="otable">
            <thead><tr><th>Carta</th><th class="r">{{ short }} %</th><th v-for="t in data.themes" :key="t.theme" class="r">{{ t.name }} %</th><th class="r">Sinergia</th></tr></thead>
            <tbody>
              <tr v-for="o in data.mine" :key="o.name">
                <td>{{ o.name }}</td>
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
</style>
