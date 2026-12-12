<script setup lang="ts">
// Mecánicas clave del mazo y cartas que existen para ellas: qué ya está, qué se tiene en otro lado y qué comprar.
const props = defineProps<{ deckId: number, canEdit: boolean }>()
const { data, refresh, pending } = await useApi(() => `/api/decks/${props.deckId}/mechanics`, { default: () => ({ catalog: [] as any[], chosen: [] as string[], mechanics: [] as any[] }) })
const pick = ref<string[]>([])
watch(() => data.value?.chosen, (v) => { pick.value = [...(v ?? [])] }, { immediate: true })
const dirty = computed(() => [...pick.value].sort().join() !== [...(data.value?.chosen ?? [])].sort().join())
const msg = ref(''), err = ref(''), saving = ref(false)
function toggle(k: string) {
  if (!props.canEdit) return
  pick.value = pick.value.includes(k) ? pick.value.filter(x => x !== k) : pick.value.length >= 4 ? pick.value : [...pick.value, k]
}
async function save() {
  saving.value = true; msg.value = ''; err.value = ''
  try {
    await adminCall(`/api/admin/decks/${props.deckId}`, { method: 'PATCH', body: { mechanics: pick.value } })
    await refresh(); msg.value = 'Guardado. La lista de cartas se busca en el próximo análisis (unos minutos).'
  } catch (e: any) { err.value = e.message } finally { saving.value = false }
}
const view = ref<Record<string, string>>({}), more = ref<Record<string, boolean>>({}), cheap = ref<Record<string, boolean>>({})
const FILTERS = [['comprar', 'Por comprar'], ['tienes', 'Tienes'], ['mazo', 'En el mazo']] as const
const shown = (m: any) => {
  const f = view.value[m.key] ?? 'comprar'
  const list = m.cards.filter((c: any) => (f === 'tienes' ? c.where === 'libre' || c.where === 'otro' : c.where === f))
  // Más jugadas primero (EDHREC); «más baratas» como opción
  const sorted = cheap.value[m.key] ? [...list].sort((a: any, b: any) => (a.usd ?? 999) - (b.usd ?? 999)) : list
  return more.value[m.key] ? sorted : sorted.slice(0, 15)
}
const total = (m: any) => { const f = view.value[m.key] ?? 'comprar'; return f === 'tienes' ? m.counts.libre + m.counts.otro : m.counts[f] }
// Las agregadas en esta visita (los datos de useApi no son reactivos en profundidad: mutar c.wish no se ve)
const added = ref<string[]>([]), adding = ref('')
async function addWish(m: any, c: any) {
  err.value = ''; adding.value = c.name
  try {
    await adminCall('/api/admin/wishlist', { body: { card: c.name, deckId: props.deckId, note: `Mecánica: ${m.label}` } })
    added.value = [...added.value, c.name]
  } catch (e: any) { err.value = e.message } finally { adding.value = '' }
}
const where = (c: any) => (c.where === 'libre' ? `Copia libre${c.free > 1 ? ` ×${c.free}` : ''}` : c.where === 'otro' ? `En ${c.decks.map((d: any) => d.name).join(', ')}` : c.where === 'mazo' ? 'En el mazo' : '')

// Traer acá: desde otro mazo (queda con el espacio libre) o desde una copia libre; elegir qué sale de este mazo
const moving = ref(''), moveFrom = ref<number | null>(null), moveOut = ref(''), busy = ref(false)
function startMove(c: any) {
  moving.value = c.name; moveOut.value = ''
  moveFrom.value = c.where === 'otro' ? c.decks[0]?.id ?? null : null
  msg.value = ''; err.value = ''
}
async function doMove(c: any) {
  busy.value = true; err.value = ''
  try {
    const r = await adminCall<any>(`/api/admin/decks/${props.deckId}/move-in`, { body: { card: c.name, fromDeckId: c.where === 'otro' ? moveFrom.value : null, out: moveOut.value || null } })
    msg.value = `${r.done.join(' · ')}. Haz el mismo cambio con las cartas físicas.`
    moving.value = ''
    await refresh()
  } catch (e: any) { err.value = e.message } finally { busy.value = false }
}
</script>

<template>
  <section class="card stack mech">
    <h2>Mecánicas clave</h2>
    <p class="small muted">Elige hasta 4. Se buscan todas las cartas que existen con esa mecánica en los colores del mazo, y se cruzan con la colección.</p>
    <div class="chips" role="group" aria-label="Mecánicas">
      <button v-for="c in data.catalog" :key="c.key" type="button" class="mchip" :class="{ on: pick.includes(c.key) }" :aria-pressed="pick.includes(c.key)" :disabled="!canEdit" @click="toggle(c.key)">{{ c.label }}</button>
    </div>
    <div v-if="canEdit && dirty" class="row" style="gap: 10px"><button type="button" class="btn primary small" :disabled="saving" @click="save">{{ saving ? 'Guardando…' : 'Guardar mecánicas' }}</button></div>
    <p v-if="msg" class="note ok" role="status">{{ msg }}</p>
    <p v-if="err" class="note err" role="alert">{{ err }}</p>
    <p v-if="pending" class="small muted">Cargando…</p>
    <div v-for="m in data.mechanics" :key="m.key" class="stack mblock">
      <div class="between" style="align-items: baseline; flex-wrap: wrap; gap: 6px">
        <h3>{{ m.label }}</h3>
        <span v-if="m.ready" class="small muted">{{ m.counts.mazo }} en el mazo · {{ m.counts.libre + m.counts.otro }} tienes · {{ m.counts.comprar }} por comprar</span>
      </div>
      <p v-if="!m.ready" class="small muted">Las cartas se buscan en el próximo análisis.</p>
      <template v-else>
        <div class="seg" role="radiogroup" :aria-label="`Filtro de ${m.label}`">
          <button v-for="[k, l] in FILTERS" :key="k" type="button" role="radio" :aria-checked="(view[m.key] ?? 'comprar') === k" :class="{ on: (view[m.key] ?? 'comprar') === k }" @click="view[m.key] = k">{{ l }}</button>
        </div>
        <label v-if="(view[m.key] ?? 'comprar') === 'comprar'" class="row small" style="gap: 6px; cursor: pointer"><input v-model="cheap[m.key]" type="checkbox"> Más baratas primero (si no, las más jugadas)</label>
        <p v-if="!shown(m).length" class="small muted">Nada aquí.</p>
        <CardTile v-for="c in shown(m)" :key="c.name" :name="c.name" :oracle-id="c.oracleId" :type="c.type" :list="shown(m)">
          <span class="small muted mtext">{{ c.text }}</span>
          <div class="row" style="gap: 10px; flex-wrap: wrap; align-items: center">
            <span v-if="c.where === 'comprar'" class="num small"><b>{{ c.clp ? fmtClp(c.clp) : 'sin precio' }}</b><span v-if="c.usd" class="muted"> · US${{ c.usd.toFixed(2) }}</span></span>
            <span v-else class="code small" :style="{ color: c.where === 'mazo' ? 'var(--gd)' : 'var(--ac)' }">{{ where(c) }}</span>
            <button v-if="canEdit && (c.where === 'otro' || c.where === 'libre') && moving !== c.name" type="button" class="obtn" @click="startMove(c)">{{ c.where === 'otro' ? 'Mover acá' : 'Usar acá' }}</button>
            <template v-if="c.where === 'comprar' && canEdit">
              <span v-if="c.wish || added.includes(c.name)" class="code small good">✓ En compras</span>
              <button v-else type="button" class="obtn" :disabled="adding === c.name" @click="addWish(m, c)">{{ adding === c.name ? 'Agregando…' : '+ Compras' }}</button>
            </template>
          </div>
          <div v-if="moving === c.name" class="mvbox">
            <label v-if="c.where === 'otro' && c.decks.length > 1" class="small">Desde
              <select v-model="moveFrom"><option v-for="d in c.decks" :key="d.id" :value="d.id">{{ d.name }}</option></select>
            </label>
            <p v-else-if="c.where === 'otro'" class="small muted">Sale de {{ c.decks[0]?.name }}; ese mazo queda con un espacio libre.</p>
            <label class="small">Sale de este mazo
              <select v-model="moveOut">
                <option value="">Ninguna por ahora (queda con una carta de más)</option>
                <option v-for="n in data.deckCards" :key="n" :value="n">{{ n }}</option>
              </select>
            </label>
            <div class="row" style="gap: 8px">
              <button type="button" class="btn primary small" :disabled="busy" @click="doMove(c)">{{ busy ? 'Moviendo…' : 'Confirmar' }}</button>
              <button type="button" class="btn small" @click="moving = ''">Cancelar</button>
            </div>
          </div>
        </CardTile>
        <button v-if="total(m) > 15 && !more[m.key]" type="button" class="btn link small" @click="more[m.key] = true">Ver las {{ total(m) }}</button>
      </template>
    </div>
  </section>
</template>

<style scoped>
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.mchip { font: 700 12px/1 var(--code); text-transform: uppercase; letter-spacing: .04em; border: 1px solid var(--ink); background: transparent; color: var(--ink); padding: 9px 12px; min-height: 36px; cursor: pointer; }
.mchip.on { background: var(--ink); color: var(--bg); }
.mchip:disabled { cursor: default; }
.mblock { border-top: 2px solid var(--ink); padding-top: 10px; gap: 8px; }
.mblock h3 { margin: 0; }
.mtext { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.mvbox { display: flex; flex-direction: column; gap: 8px; border: 1px solid var(--ink); padding: 10px; margin-top: 4px; }
.mvbox label { display: flex; flex-direction: column; gap: 4px; }
.mvbox select { min-height: 38px; max-width: 100%; }
.obtn { font: 700 12px/1 var(--code); border: 1px solid var(--ink); background: transparent; color: var(--ink); padding: 8px 10px; min-height: 34px; cursor: pointer; }
.obtn:hover { background: var(--ink); color: var(--bg); }
</style>
