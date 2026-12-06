<script setup lang="ts">
useHead({ title: 'Colección' })
const q = ref('')
const { data, refresh } = await useFetch('/api/collection', { query: { q }, watch: [q], default: () => ({ results: [] as any[], repeated: [] as any[], inventory: [] as any[] }) })
const { data: me } = useMe()
const err = ref('')
async function setFree(card: string, qty: number | null) {
  err.value = ''
  try { await adminCall('/api/admin/inventory', { method: 'PUT', body: { card, freeQty: qty } }); await refresh() } catch (e: any) { err.value = e.message }
}
const SOURCE: Record<string, string> = { respuesta: 'tu respuesta', salida: 'salió de un mazo', importacion: 'importada' }
</script>

<template>
  <main class="wrap">
    <h1>Colección</h1>
    <label class="field">¿Dónde está una carta?<input v-model.lazy="q" type="search" placeholder="Escribe el nombre y presiona Enter"></label>
    <div v-if="q" class="card">
      <p v-if="!data.results.length" class="muted small">No está en ningún mazo ni en tus copias libres registradas.</p>
      <div v-for="c in data.results" :key="c.name" class="between line">
        <strong>{{ c.name }}</strong>
        <span class="small muted">{{ c.decks.map((d: any) => d.name).join(', ') || 'Ningún mazo' }}{{ c.free != null ? ` · ${c.free} libre(s)` : '' }}</span>
      </div>
    </div>
    <p v-if="err" class="note err" role="alert">{{ err }}</p>

    <div class="grid">
      <section class="card">
        <h2>Copias libres (fuera de los mazos)</h2>
        <p class="small muted">Se llena con tus respuestas en las sugerencias y con las cartas que salen de un mazo. Tus carpetas aún no están cargadas.</p>
        <p v-if="!data.inventory.length" class="small muted">Todavía no hay registros.</p>
        <div v-for="i in data.inventory" :key="i.name" class="between line">
          <span><strong>{{ i.name }}</strong> <span class="small muted">· {{ SOURCE[i.source] ?? i.source }}</span></span>
          <span class="row">
            <span class="num">{{ i.free }} libre{{ i.free === 1 ? '' : 's' }}</span>
            <template v-if="me?.admin">
              <button class="btn link" type="button" :aria-label="`Una copia menos de ${i.name}`" @click="setFree(i.name, Math.max(0, i.free - 1))">−1</button>
              <button class="btn link" type="button" :aria-label="`Una copia más de ${i.name}`" @click="setFree(i.name, i.free + 1)">+1</button>
            </template>
          </span>
        </div>
      </section>
      <section class="card">
        <h2>Cartas en más de un mazo</h2>
        <p class="small muted">Cada mazo tiene su copia física: esto es lo que tienes repetido.</p>
        <div v-for="c in data.repeated" :key="c.name" class="between line">
          <span><strong>{{ c.decks.length }} ×</strong> {{ c.name }}</span>
          <span class="small muted">{{ c.decks.map((d: any) => d.name.split(',')[0]).join(', ') }}</span>
        </div>
      </section>
    </div>
  </main>
</template>

<style scoped>
.line { padding: 8px 0; border-bottom: 1px solid var(--ln); font-size: 14px; }
</style>
