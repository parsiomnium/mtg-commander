<script setup lang="ts">
useHead({ title: 'Mis mazos' })
const q = ref('')
// En paralelo: las tres consultas no dependen entre sí
const [{ data }, { data: news }, { data: found }] = await Promise.all([
  useApi('/api/decks', { default: () => ({ fx: null, decks: [] as any[] }) }),
  useApi('/api/news', { default: () => ({ newCards: [] as any[], drops: [] as any[] }) }),
  useApi('/api/collection', { query: { q }, watch: [q], default: () => ({ results: [] as any[] }) }),
])
const main = computed(() => data.value.decks.filter((d: any) => d.tier === 'principal'))
const rest = computed(() => data.value.decks.filter((d: any) => d.tier !== 'principal'))
const total = computed(() => data.value.decks.reduce((a: number, d: any) => a + (d.clp ?? 0), 0))
const cards = computed(() => data.value.decks.reduce((a: number, d: any) => a + (d.total ?? 0), 0))
const showSplit = ref(false)
const split = computed(() => [...data.value.decks].filter((d: any) => d.clp).sort((a: any, b: any) => b.clp - a.clp)
  .map((d: any) => ({ ...d, color: deckColors(d.identity).hex, pct: total.value ? d.clp / total.value * 100 : 0 })))
const art = (d: any) => (d.commanderOid ? `url(/img/art_crop/${d.commanderOid}), ${deckColors(d.identity).art}` : deckColors(d.identity).art)
const short = (n: string) => n.split(',')[0]
const sizeNote = (d: any) => (d.total === 100 ? '' : d.total < 100 ? `faltan ${100 - d.total}` : `sobran ${d.total - 100}`)

// Tabla de secundarios ordenable
const view = useCookie<'tabla' | 'galeria'>('vista_mazos', { default: () => 'tabla' })
const sortKey = ref<'name' | 'total' | 'bracket' | 'clp' | 'suggestions'>('name')
const sortDir = ref(1)
function sortBy(k: typeof sortKey.value) { if (sortKey.value === k) sortDir.value *= -1; else { sortKey.value = k; sortDir.value = k === 'name' ? 1 : -1 } }
const sorted = computed(() => [...rest.value].sort((a: any, b: any) => {
  const va = a[sortKey.value] ?? -1, vb = b[sortKey.value] ?? -1
  return (typeof va === 'string' ? va.localeCompare(vb) : va - vb) * sortDir.value
}))
const COLS = [['name', 'Mazo'], ['total', 'Cartas'], ['bracket', 'Bracket'], ['clp', 'Valor'], ['suggestions', 'Sug.']] as const
const arrow = (k: string) => (sortKey.value === k ? (sortDir.value > 0 ? ' ↑' : ' ↓') : '')
</script>

<template>
  <main class="wrap">
    <div class="between" style="align-items: flex-end">
      <h1>Mazos</h1>
      <button type="button" class="value code muted" :aria-expanded="showSplit" @click="showSplit = !showSplit">
        {{ data.decks.length }} mazos · {{ cards.toLocaleString('es-CL') }} cartas · {{ fmtClp(total) }} <span class="lnk">{{ showSplit ? 'ocultar' : 'detalle' }}</span>
      </button>
    </div>
    <div v-if="news.newCards.length || news.drops.length" class="newsline">
      <NuxtLink v-if="news.newCards.length" to="/compras#nuevas" class="code"><span style="color: var(--ac)">● {{ news.newCards.length }} cartas nuevas</span> para tus comandantes ›</NuxtLink>
      <NuxtLink v-if="news.drops.length" to="/compras" class="code"><span style="color: var(--gd)">↓ {{ news.drops.length }} bajaron de precio</span> en tu lista de compras ›</NuxtLink>
    </div>
    <div v-if="showSplit" class="card split">
      <p class="code muted">Card Kingdom, impresión más barata · dólar {{ data.fx ? `$${fmtNum(data.fx.clp_per_usd)} (${fmtDate(data.fx.date)})` : 'sin datos' }}</p>
      <div v-for="d in split" :key="d.id" class="srow">
        <span class="small">{{ short(d.name) }}</span>
        <span class="bar"><i :style="{ width: d.pct + '%', background: d.color }" /></span>
        <span class="num small" style="text-align: right">{{ fmtClp(d.clp) }}</span>
      </div>
    </div>

    <label class="field search">
      <span>¿Dónde está una carta?</span>
      <input v-model.lazy="q" type="search" placeholder="Escribe el nombre y presiona Enter" autocomplete="off">
    </label>
    <div v-if="q && found.results.length" class="card">
      <div v-for="c in found.results" :key="c.name" class="between">
        <strong>{{ c.name }}</strong>
        <span class="small muted">{{ c.decks.map((d: any) => d.name).join(', ') }}<template v-if="c.free"> · {{ c.free }} libre(s)</template></span>
      </div>
    </div>
    <p v-else-if="q" class="muted small">No está en ningún mazo ni en tus copias libres registradas.</p>

    <section v-if="main.length" class="stack">
      <p class="code muted sec">A · Principales</p>
      <div class="main-grid">
        <NuxtLink v-for="d in main" :key="d.id" :to="`/mazos/${d.id}`" class="hero" :style="{ '--ink-d': deckColors(d.identity).accent, '--hex-d': deckColors(d.identity).hex }">
          <div class="hart" :style="{ backgroundImage: art(d) }" />
          <div class="hbody">
            <p class="code" style="color: var(--ink-d)">{{ deckCode(d) }}</p>
            <b class="h hname">{{ short(d.name) }}</b>
            <ManaPips :identity="d.identity" />
            <table class="spec">
              <tbody>
                <tr><td class="code muted">Cartas</td><td class="num">{{ d.total }} <span v-if="sizeNote(d)" style="color: var(--wn)">({{ sizeNote(d) }})</span></td></tr>
                <tr><td class="code muted">Bracket of. / juegas</td><td class="num">B{{ d.bracket ?? '—' }} / B{{ d.playsAs ?? d.bracket ?? '—' }}</td></tr>
                <tr><td class="code muted">Valor</td><td class="num">{{ fmtClp(d.clp) }}</td></tr>
              </tbody>
            </table>
            <div class="hfoot">
              <span class="code" style="color: var(--ac)">{{ d.suggestions }} sugerencias →</span>
              <span class="barcode" aria-hidden="true" />
            </div>
          </div>
        </NuxtLink>
      </div>
    </section>

    <section class="stack">
      <div class="between sec-line">
        <p class="code muted">B · Secundarios</p>
        <span class="row" style="gap: 18px">
          <span class="seg" role="radiogroup" aria-label="Vista">
            <button type="button" role="radio" :aria-checked="view === 'tabla'" :class="{ on: view === 'tabla' }" @click="view = 'tabla'">Tabla</button>
            <button type="button" role="radio" :aria-checked="view === 'galeria'" :class="{ on: view === 'galeria' }" @click="view = 'galeria'">Galería</button>
          </span>
          <NuxtLink to="/mazos/nuevo" class="code">+ Agregar mazo</NuxtLink>
        </span>
      </div>
      <div v-if="view === 'tabla'" class="scroll">
        <table class="dtable">
          <thead>
            <tr>
              <th class="w-n hide-sm">Nº</th><th class="w-a" />
              <th v-for="[k, l] in COLS" :key="k" :class="{ r: k === 'clp' || k === 'suggestions', 'hide-sm': k === 'suggestions' }" :aria-sort="sortKey === k ? (sortDir > 0 ? 'ascending' : 'descending') : 'none'">
                <button type="button" class="sort" @click="sortBy(k)">{{ l }}{{ arrow(k) }}</button>
              </th>
              <th class="hide-sm">Colores</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="d in sorted" :key="d.id">
              <td class="code muted hide-sm">{{ String(d.id).padStart(3, '0') }}</td>
              <td><NuxtLink :to="`/mazos/${d.id}`" class="thumb" :style="{ backgroundImage: art(d) }" :aria-label="short(d.name)" /></td>
              <td><NuxtLink :to="`/mazos/${d.id}`" class="dlink"><b>{{ short(d.name) }}</b></NuxtLink></td>
              <td class="num">{{ d.total }}<span v-if="sizeNote(d)" style="color: var(--wn)" class="hide-sm"> · {{ sizeNote(d) }}</span></td>
              <td class="num">B{{ d.bracket ?? '—' }}<span v-if="d.playsAs && d.playsAs !== d.bracket" class="muted"> / B{{ d.playsAs }}</span></td>
              <td class="num r">{{ fmtClp(d.clp) }}</td>
              <td class="num r hide-sm" style="color: var(--ac)">{{ d.suggestions || '—' }}</td>
              <td class="hide-sm"><ManaPips :identity="d.identity" :size="12" /></td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else class="rest-grid">
        <NuxtLink v-for="d in sorted" :key="d.id" :to="`/mazos/${d.id}`" class="tilecard">
          <div class="art" :style="{ backgroundImage: art(d) }" />
          <p class="code" :style="{ color: deckColors(d.identity).accent }">{{ deckCode(d) }}</p>
          <b>{{ short(d.name) }}</b>
          <span class="num small">{{ d.total }} · B{{ d.bracket ?? '—' }} · {{ fmtClp(d.clp) }}</span>
        </NuxtLink>
      </div>
    </section>
    <p v-if="!data.decks.length" class="note warn">Aún no hay mazos. Agrega uno pegando la exportación de Moxfield.</p>
  </main>
</template>

<style scoped>
.value { background: none; border: 0; padding: 0; cursor: pointer; text-align: right; }
.lnk { color: var(--ac); text-decoration: underline; text-underline-offset: 3px; margin-left: 6px; }
.split { gap: 6px; }
.newsline { display: flex; gap: 10px 28px; flex-wrap: wrap; margin-top: -8px; }
.newsline a { color: var(--ink); text-decoration: none; }
.newsline a:hover { text-decoration: underline; }
.srow { display: grid; grid-template-columns: 160px minmax(0, 1fr) 110px; gap: 10px; align-items: center; }
.sec { border-top: 1px solid var(--ink); padding-top: 8px; }
.sec-line { border-top: 1px solid var(--ink); padding-top: 8px; align-items: center; }
.main-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 520px), 1fr)); gap: 28px 44px; }
.hero { display: grid; grid-template-columns: minmax(160px, 260px) minmax(0, 1fr); gap: 22px; color: var(--ink); text-decoration: none; }
.hart { aspect-ratio: 4 / 3; align-self: start; background-size: cover; background-position: center 30%; border-top: 6px solid var(--hex-d); }
.hbody { display: flex; flex-direction: column; gap: 8px; }
.hname { font-size: clamp(26px, 2.8vw, 36px); display: block; }
.hero:hover .hname { text-decoration: underline; text-decoration-thickness: 3px; text-decoration-color: var(--hex-d); }
.spec td { padding: 7px 10px 7px 0; }
.spec td:first-child { width: 48%; }
.hfoot { margin-top: auto; display: flex; justify-content: space-between; align-items: center; gap: 12px; padding-top: 6px; }
.w-n { width: 48px; }
.w-a { width: 62px; }
.sort { background: none; border: 0; padding: 0; cursor: pointer; font: inherit; color: inherit; text-transform: inherit; letter-spacing: inherit; }
.thumb { display: block; width: 48px; height: 32px; background-size: cover; background-position: center 30%; }
.dlink { color: var(--ink); text-decoration: none; }
.dlink:hover { text-decoration: underline; }
.rest-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 22px 18px; }
.tilecard { display: flex; flex-direction: column; gap: 4px; color: var(--ink); text-decoration: none; }
.tilecard .art { aspect-ratio: 4 / 3; background-size: cover; background-position: center 30%; margin-bottom: 6px; }
.tilecard b { font-size: 15px; line-height: 1.2; }
@media (max-width: 600px) {
  .hero { grid-template-columns: 1fr; }
  .hart { aspect-ratio: 16 / 9; }
  .value { text-align: left; }
}
</style>
