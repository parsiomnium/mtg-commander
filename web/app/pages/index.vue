<script setup lang="ts">
useHead({ title: 'Mis mazos' })
const { data } = await useFetch('/api/decks', { default: () => ({ fx: null, decks: [] as any[] }) })
const { data: sugg } = await useFetch('/api/suggestions', { default: () => ({ suggestions: [] as any[] }) })
const q = ref('')
const { data: found } = await useFetch('/api/collection', { query: { q }, watch: [q], default: () => ({ results: [] as any[] }) })
const groups = computed(() => [
  { key: 'principal', label: 'Principal', decks: data.value.decks.filter((d: any) => d.tier === 'principal') },
  { key: 'secundario', label: 'Secundario', decks: data.value.decks.filter((d: any) => d.tier === 'secundario') },
])
</script>

<template>
  <main class="wrap">
    <div class="between">
      <h1>Mis mazos</h1>
      <NuxtLink to="/mazos/nuevo" class="btn">Agregar mazo</NuxtLink>
    </div>

    <label class="field">
      ¿Dónde está una carta?
      <input v-model.lazy="q" type="search" placeholder="Escribe el nombre y presiona Enter" autocomplete="off">
    </label>
    <div v-if="q && found.results.length" class="card">
      <div v-for="c in found.results" :key="c.name" class="between">
        <strong>{{ c.name }}</strong>
        <span class="small muted">
          <template v-if="c.decks.length">{{ c.decks.map((d: any) => d.name).join(', ') }}</template>
          <template v-if="c.free"> · {{ c.free }} libre{{ c.free > 1 ? 's' : '' }}</template>
        </span>
      </div>
    </div>
    <p v-else-if="q" class="muted small">No está en ningún mazo ni en tus copias libres registradas.</p>

    <NuxtLink v-if="sugg.suggestions.length" to="/sugerencias" class="btn soft" style="justify-content: space-between">
      <span>{{ sugg.suggestions.length }} sugerencia{{ sugg.suggestions.length > 1 ? 's' : '' }} nueva{{ sugg.suggestions.length > 1 ? 's' : '' }}</span>
      <span aria-hidden="true">›</span>
    </NuxtLink>

    <section v-for="g in groups" :key="g.key" class="stack">
      <h2 class="muted small">{{ g.label }} · {{ g.decks.length }}</h2>
      <p v-if="!g.decks.length" class="muted small">Ningún mazo en este nivel.</p>
      <div class="grid">
        <NuxtLink v-for="d in g.decks" :key="d.id" :to="`/mazos/${d.id}`" class="card deck">
          <div class="row" style="flex-wrap: nowrap">
            <ManaPips :identity="d.identity" />
            <strong class="name">{{ d.name }}</strong>
            <span class="num small" :style="{ color: d.total !== 100 ? 'var(--wn)' : 'var(--mu)' }">{{ d.total }} cartas</span>
          </div>
          <div class="row small muted">
            <span>Bracket {{ d.bracket ?? "—" }}{{ d.playsAs && d.playsAs !== d.bracket ? ` · lo juegas en ${d.playsAs}` : "" }}</span>
            <span>·</span>
            <span>{{ d.gameChangers ?? '—' }} Game Changers</span>
            <span>·</span>
            <span class="num">{{ fmtClp(d.clp) }}</span>
          </div>
          <div class="row small">
            <span v-if="d.building" class="chip warn">En construcción</span>
            <span v-if="d.total > 100" class="chip warn">Sobran {{ d.total - 100 }}</span>
            <span v-if="d.suggestions" class="chip ac">{{ d.suggestions }} sugerencia{{ d.suggestions > 1 ? 's' : '' }}</span>
            <span class="muted">Actualizado {{ fmtDate(d.updatedAt) }}</span>
          </div>
        </NuxtLink>
      </div>
    </section>
    <p v-if="!data.decks.length" class="note warn">Aún no hay mazos. Agrega uno pegando la exportación de Moxfield.</p>
    <p class="small muted">Precios: Card Kingdom (impresión más barata) × dólar observado {{ data.fx ? `del ${fmtDate(data.fx.date)} (${fmtNum(data.fx.clp_per_usd)})` : '(aún sin datos)' }}.</p>
  </main>
</template>

<style scoped>
.deck { color: var(--ink); text-decoration: none; gap: 8px; }
.deck:hover { border-color: var(--ac); }
.name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
