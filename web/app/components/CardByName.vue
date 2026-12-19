<script setup lang="ts">
// El mismo modal de las cartas del mazo, para listas por nombre (colección, compras, búsqueda).
// Muestra al tiro lo que ya trae la lista y completa con /api/cards/info (texto, precio y dónde está).
const props = defineProps<{ list: any[], index: number }>()
const emit = defineEmits<{ 'update:index': [number] }>()
const ROLE_LABEL: Record<string, string> = { ramp: 'Ramp', robo: 'Robo', removal: 'Removal', wipes: 'Wipes', proteccion: 'Protección', tutores: 'Tutores', counters: 'Counters' }
const cache = reactive(new Map<string, any>())
const base = computed(() => (props.index >= 0 ? props.list[props.index] ?? null : null))
watch(base, async (b) => {
  if (!b || cache.has(b.name)) return
  try { cache.set(b.name, await $fetch('/api/cards/info', { query: { name: b.name } })) } catch { cache.set(b.name, {}) }
}, { immediate: true })
const card = computed(() => {
  const b = base.value
  if (!b) return null
  const info = cache.get(b.name) ?? {}
  const merged: any = { ...b }
  for (const [k, v] of Object.entries(info)) if (v != null && !(Array.isArray(v) && !v.length && Array.isArray(b[k]) && b[k].length)) merged[k] = v
  return merged
})
const loaded = computed(() => !!(base.value && cache.has(base.value.name)))
const short = (n: string) => n.split(',')[0]

// Agregar a un mazo propio: desde una copia libre o moviéndola de otro mazo (que queda con el espacio libre)
const { data: me } = useMe()
const canEdit = computed(() => !!me.value?.admin && (!me.value?.viewing || me.value.viewing.id === me.value.user?.id))
const { data: decksData } = useApi('/api/decks', { default: () => ({ decks: [] as any[] }), lazy: true, server: false })
const open = ref(false), target = ref<number | null>(null), from = ref<number | null>(null), out = ref(''), outs = ref<string[]>([])
const busy = ref(false), msg = ref(''), err = ref('')
watch(base, () => { open.value = false; msg.value = ''; err.value = ''; target.value = null; out.value = '' })
const fits = computed(() => {
  const ci = card.value?.identity ?? ''
  const inIt = new Set((card.value?.decks ?? []).map((d: any) => d.id))
  return (decksData.value?.decks ?? []).filter((d: any) => !inIt.has(d.id) && [...ci].every(c => (d.identity ?? '').includes(c)))
})
watch(target, async (t) => {
  out.value = ''; outs.value = []
  if (!t) return
  try { outs.value = (await $fetch<any>(`/api/decks/${t}/names`)).names } catch { outs.value = [] }
})
function start() {
  open.value = true; msg.value = ''; err.value = ''
  from.value = card.value?.free ? null : card.value?.decks?.[0]?.id ?? null
}
async function confirm() {
  if (!target.value) { err.value = 'Elige el mazo'; return }
  busy.value = true; err.value = ''
  try {
    const r = await adminCall<any>(`/api/admin/decks/${target.value}/move-in`, { body: { card: card.value.name, fromDeckId: from.value, out: out.value || null } })
    msg.value = `${r.done.join(' · ')}. Haz el mismo cambio con las cartas físicas.`
    open.value = false
    cache.delete(card.value.name)
    cache.set(card.value.name, await $fetch('/api/cards/info', { query: { name: card.value.name } }))
  } catch (e: any) { err.value = e.message } finally { busy.value = false }
}
const WISH_LABEL: Record<string, string> = { pendiente: 'En compras', comprada: 'Comprada', en_camino: 'En camino', llego: 'Llegó' }
const wishBusy = ref(false)
async function toCompras() {
  wishBusy.value = true; err.value = ''
  try {
    await adminCall('/api/admin/wishlist', { body: { card: card.value.name, deckId: base.value?.deckId ?? null } })
    cache.set(card.value.name, { ...(cache.get(card.value.name) ?? {}), wishlist: 'pendiente' })
  } catch (e: any) { err.value = e.message } finally { wishBusy.value = false }
}
</script>

<template>
  <CardModal :card="card" :role-label="ROLE_LABEL" :has-prev="index > 0" :has-next="index >= 0 && index < list.length - 1"
    @close="emit('update:index', -1)" @prev="emit('update:index', index - 1)" @next="emit('update:index', index + 1)">
    <div v-if="card" class="where small">
      <b>Dónde está:</b>
      <template v-if="loaded">
        <span>{{ card.free ? `${card.free} libre${card.free > 1 ? 's' : ''}` : 'sin copias libres' }}</span>
        <NuxtLink v-for="d in card.decks" :key="d.id" :to="`/mazos/${d.id}`" @click="emit('update:index', -1)">{{ short(d.name) }}{{ d.quantity > 1 ? ` ×${d.quantity}` : '' }}</NuxtLink>
        <span v-if="!card.free && !card.decks?.length" class="muted">no está en la colección</span>
      </template>
      <span v-else class="muted">cargando…</span>
    </div>
    <div v-if="card && loaded && canEdit" class="addto">
      <span v-if="card.wishlist" class="tag" style="color: var(--gd)">✓ {{ WISH_LABEL[card.wishlist] ?? 'En compras' }}</span>
      <button v-else type="button" class="btn small" :disabled="wishBusy" @click="toCompras">{{ wishBusy ? 'Agregando…' : '+ Compras' }}</button>
    </div>
    <div v-if="card && loaded && canEdit && !card.isLand && (card.free || card.decks?.length)" class="addto">
      <button v-if="!open" type="button" class="btn small" @click="start">Agregar a un mazo</button>
      <div v-else class="addbox">
        <label class="small">Mazo
          <select v-model="target"><option :value="null" disabled>Elegir…</option><option v-for="d in fits" :key="d.id" :value="d.id">{{ short(d.name) }}</option></select>
        </label>
        <label class="small">Viene de
          <select v-model="from">
            <option v-if="card.free" :value="null">Copia libre</option>
            <option v-for="d in card.decks" :key="d.id" :value="d.id">{{ short(d.name) }} (queda con un espacio libre)</option>
          </select>
        </label>
        <label v-if="target" class="small">Sale del mazo
          <select v-model="out"><option value="">Ninguna por ahora (queda con una carta de más)</option><option v-for="n in outs" :key="n" :value="n">{{ n }}</option></select>
        </label>
        <div class="row" style="gap: 8px">
          <button type="button" class="btn primary small" :disabled="busy || !target" @click="confirm">{{ busy ? 'Agregando…' : 'Confirmar' }}</button>
          <button type="button" class="btn small" @click="open = false">Cancelar</button>
        </div>
      </div>
      <p v-if="!fits.length && open" class="small muted">Ningún otro mazo tiene los colores de esta carta.</p>
    </div>
    <p v-if="msg" class="note ok small" role="status">{{ msg }}</p>
    <p v-if="err" class="note err small" role="alert">{{ err }}</p>
  </CardModal>
</template>

<style scoped>
.where { display: flex; gap: 10px; flex-wrap: wrap; align-items: baseline; }
.where a { color: var(--ink); }
.addto { margin-top: 10px; }
.addbox { display: flex; flex-direction: column; gap: 8px; border: 1px solid var(--ink); padding: 10px; }
.addbox label { display: flex; flex-direction: column; gap: 4px; }
.addbox select { min-height: 38px; max-width: 100%; }
</style>
