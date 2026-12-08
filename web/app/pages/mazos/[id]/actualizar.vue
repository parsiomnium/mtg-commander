<script setup lang="ts">
const route = useRoute()
const id = Number(route.params.id)
const { data: deck } = await useFetch(`/api/decks/${id}`, { pick: ['deck'] })
useHead({ title: 'Actualizar lista' })
const text = ref('')
const preview = ref<any>(null)
const reasons = reactive<Record<string, string>>({})
const general = ref('')
const error = ref(''), saved = ref<any>(null), busy = ref(false)

async function check() {
  error.value = ''; saved.value = null; busy.value = true
  try { preview.value = await adminCall('/api/admin/decks/preview', { body: { text: text.value, deckId: id } }) }
  catch (e: any) { error.value = e.message } finally { busy.value = false }
}
async function save() {
  error.value = ''; busy.value = true
  try {
    const r: Record<string, string> = {}
    for (const n of [...Object.keys(preview.value.added), ...Object.keys(preview.value.removed)]) {
      const v = (reasons[n] || general.value).trim()
      if (v) r[n] = v
    }
    saved.value = await adminCall('/api/admin/decks/save', { body: { text: text.value, deckId: id, reasons: r, note: general.value || null } })
    preview.value = null; text.value = ''
  } catch (e: any) { error.value = e.message } finally { busy.value = false }
}
const BASICS = ['Plains', 'Island', 'Swamp', 'Mountain', 'Forest', 'Wastes']
const changeCount = computed(() => preview.value ? Object.keys(preview.value.added).length + Object.keys(preview.value.removed).length : 0)
</script>

<template>
  <main class="wrap" style="max-width: 760px">
    <NuxtLink :to="`/mazos/${id}`" class="small">‹ {{ deck?.deck.name ?? 'Mazo' }}</NuxtLink>
    <h1>Actualizar lista</h1>
    <p class="muted">Exporta el mazo desde Moxfield y pégalo aquí. Verás qué entra y qué sale antes de guardar.</p>
    <label class="field">Lista exportada de Moxfield<textarea v-model="text" rows="10" @input="preview = null" /></label>
    <button class="btn" type="button" :disabled="!text.trim() || busy" @click="check">Revisar cambios</button>
    <p v-if="error" class="note err" role="alert">{{ error }}</p>
    <p v-if="saved" class="note ok" role="status">
      {{ saved.status === 'sin cambios' ? 'La lista no tiene cambios.' : 'Guardada como versión nueva. Las cartas que salieron quedaron como copias libres en tu inventario.' }}
      <NuxtLink :to="`/mazos/${id}`">Ver el mazo</NuxtLink>
    </p>

    <template v-if="preview">
      <div class="row">
        <div class="tile"><span class="small muted">Entran</span><b style="color: var(--gd)">+{{ Object.values(preview.added).reduce((a: number, b: any) => a + b, 0) }}</b></div>
        <div class="tile"><span class="small muted">Salen</span><b style="color: var(--rd)">−{{ Object.values(preview.removed).reduce((a: number, b: any) => a + b, 0) }}</b></div>
        <div class="tile"><span class="small muted">Sin reconocer</span><b>{{ preview.notFound.length }}</b></div>
        <div class="tile"><span class="small muted">Total</span><b :style="{ color: preview.total < 100 ? 'var(--wn)' : undefined }">{{ preview.total }}/100</b></div>
      </div>
      <p v-if="Object.keys(preview.renamed ?? {}).length" class="note">Nombre alternativo: <span v-for="(real, alt, k) in preview.renamed" :key="alt">{{ k ? ' · ' : '' }}{{ alt }} = <b>{{ real }}</b></span>. Se guarda con el nombre de reglas.</p>
      <p v-if="preview.notFound.length" class="note warn">Scryfall no reconoce: {{ preview.notFound.join(', ') }}.</p>
      <p v-if="!changeCount" class="note ok">No hay cambios respecto de la versión guardada.</p>
      <label v-if="changeCount" class="field">Motivo general (opcional)<input v-model="general" placeholder="Por ejemplo: sugerencia aceptada, faltaba ramp"></label>
      <div v-for="(q, n) in preview.added" :key="'in' + n" class="card">
        <div class="between"><strong>{{ n }}</strong><span class="small" style="color: var(--gd)">Entra{{ q > 1 ? ` ×${q}` : '' }}{{ preview.origins[n]?.decks.length ? ` · está en ${preview.origins[n].decks.join(', ')}` : '' }}{{ preview.origins[n]?.free ? ' · usa una copia libre' : '' }}</span></div>
        <input v-model="reasons[n]" class="reason" :aria-label="`Motivo de ${n}`" placeholder="Motivo (opcional)">
      </div>
      <div v-for="(q, n) in preview.removed" :key="'out' + n" class="card">
        <div class="between"><strong>{{ n }}</strong><span class="small" style="color: var(--rd)">Sale{{ q > 1 ? ` ×${q}` : '' }}{{ BASICS.includes(String(n)) ? '' : ' · queda como copia libre' }}</span></div>
        <input v-model="reasons[n]" class="reason" :aria-label="`Motivo de ${n}`" placeholder="Motivo (opcional)">
      </div>
      <button v-if="changeCount" class="btn primary" type="button" :disabled="busy" @click="save">Guardar versión nueva</button>
    </template>
  </main>
</template>

<style scoped>
.reason { min-height: 40px; padding: 0 10px; border: 1px solid var(--ink); background: var(--sf); color: var(--ink); }
</style>
