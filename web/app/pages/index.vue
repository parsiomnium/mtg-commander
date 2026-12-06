<script setup lang="ts">
useHead({ title: 'Mis mazos' })
const { data } = await useFetch('/api/decks', { default: () => ({ fx: null, decks: [] as any[] }) })
const q = ref('')
const { data: found } = await useFetch('/api/collection', { query: { q }, watch: [q], default: () => ({ results: [] as any[] }) })
const main = computed(() => data.value.decks.filter((d: any) => d.tier === 'principal'))
const rest = computed(() => data.value.decks.filter((d: any) => d.tier !== 'principal'))
const total = computed(() => data.value.decks.reduce((a: number, d: any) => a + (d.clp ?? 0), 0))
const cards = computed(() => data.value.decks.reduce((a: number, d: any) => a + (d.total ?? 0), 0))
const showSplit = ref(false)
const split = computed(() => [...data.value.decks].filter((d: any) => d.clp).sort((a: any, b: any) => b.clp - a.clp)
  .map((d: any) => ({ ...d, color: deckColors(d.identity).accent, pct: total.value ? d.clp / total.value * 100 : 0 })))
const art = (d: any) => (d.commanderOid ? `url(/img/art_crop/${d.commanderOid}), ${deckColors(d.identity).art}` : deckColors(d.identity).art)
const meta = (d: any) => [
  d.total === 100 ? null : d.total < 100 ? `${d.total}/100` : `Sobran ${d.total - 100}`,
  `oficial ${d.bracket ?? '—'}`, d.playsAs && d.playsAs !== d.bracket ? `lo juegas en ${d.playsAs}` : null,
].filter(Boolean).join(' · ')
</script>

<template>
  <main class="wrap">
    <div class="between" style="align-items: flex-end">
      <h1>Mis mazos</h1>
      <button type="button" class="value" :aria-expanded="showSplit" @click="showSplit = !showSplit">
        <span>Colección <b class="num">{{ fmtClp(total) }}</b> · {{ data.decks.length }} mazos · {{ cards.toLocaleString('es-CL') }} cartas</span>
        <span class="mini" aria-hidden="true"><i v-for="d in split" :key="d.id" :style="{ flex: d.clp, background: d.color }" /></span>
        <span class="link">{{ showSplit ? 'Ocultar' : 'Detalle' }}</span>
      </button>
    </div>
    <div v-if="showSplit" class="card split">
      <p class="small muted">Card Kingdom, impresión más barata · dólar {{ data.fx ? `$${fmtNum(data.fx.clp_per_usd)} (${fmtDate(data.fx.date)})` : 'sin datos' }}</p>
      <div v-for="d in split" :key="d.id" class="srow">
        <span class="small">{{ d.name.split(',')[0] }}</span>
        <span class="bar"><i :style="{ width: d.pct + '%', background: d.color }" /></span>
        <span class="small num">{{ fmtClp(d.clp) }}</span>
      </div>
    </div>

    <label class="field search">
      <span class="row"><Icon name="coleccion" /> ¿Dónde está una carta?</span>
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
      <h2>Principales</h2>
      <div class="main-grid">
        <NuxtLink v-for="d in main" :key="d.id" :to="`/mazos/${d.id}`" class="hero" :style="{ backgroundImage: art(d) }">
          <div class="shade">
            <div>
              <ManaPips :identity="d.identity" :size="22" />
              <b class="hname">{{ d.name }}</b>
              <span class="small">{{ meta(d) }}</span>
            </div>
            <div class="right">
              <span class="hval num">{{ fmtClp(d.clp) }}</span>
              <span v-if="d.suggestions" class="tag">{{ d.suggestions }} sugerencias</span>
            </div>
          </div>
        </NuxtLink>
      </div>
    </section>

    <section class="stack">
      <div class="between"><h2>Secundarios</h2><NuxtLink to="/mazos/nuevo" class="small">+ Agregar mazo</NuxtLink></div>
      <div class="rest-grid">
        <NuxtLink v-for="d in rest" :key="d.id" :to="`/mazos/${d.id}`" class="tilecard">
          <div class="art" :style="{ backgroundImage: art(d) }"><ManaPips :identity="d.identity" :size="18" /></div>
          <div class="tbody">
            <b>{{ d.name.split(',')[0] }}</b>
            <span class="small muted">{{ meta(d) }}</span>
            <span class="small num">{{ fmtClp(d.clp) }}</span>
          </div>
        </NuxtLink>
      </div>
    </section>
    <p v-if="!data.decks.length" class="note warn">Aún no hay mazos. Agrega uno pegando la exportación de Moxfield.</p>
  </main>
</template>

<style scoped>
.value { display: flex; align-items: center; gap: 12px; padding: 8px 14px; border-radius: 12px; background: var(--sf); border: 1px solid var(--ln); font-size: 13px; color: var(--mu); cursor: pointer; flex-wrap: wrap; }
.value b { color: var(--ink); }
.mini { display: flex; width: 110px; height: 6px; border-radius: 3px; overflow: hidden; background: var(--ln); }
.mini i { display: block; height: 100%; }
.link { color: var(--mana-U); font-weight: 600; }
.split { gap: 6px; }
.srow { display: grid; grid-template-columns: 160px minmax(0, 1fr) 100px; gap: 10px; align-items: center; }
.srow .bar i { position: absolute; inset: 0 auto 0 0; border-radius: 6px; }
.search input { font-size: 16px; }
.main-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: 18px; }
.hero { height: 250px; border-radius: 22px; overflow: hidden; position: relative; background-size: cover; background-position: center 30%; color: #fff; text-decoration: none; }
.shade { position: absolute; inset: auto 0 0 0; padding: 20px; background: linear-gradient(0deg, rgba(10, 10, 14, .85), rgba(10, 10, 14, 0)); display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; }
.hname { display: block; font-family: var(--display); font-size: 28px; line-height: 1.05; margin: 8px 0 2px; }
.right { display: flex; flex-direction: column; align-items: flex-end; gap: 6px; }
.hval { font-size: 18px; font-weight: 700; }
.tag { font-size: 12px; padding: 3px 9px; border-radius: 999px; background: #fff; color: var(--ink); font-weight: 600; white-space: nowrap; }
.rest-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 14px; }
.tilecard { border-radius: 16px; overflow: hidden; background: var(--sf); border: 1px solid var(--ln); display: flex; flex-direction: column; color: var(--ink); text-decoration: none; }
.tilecard:hover { border-color: var(--ink); }
.art { height: 110px; background-size: cover; background-position: center 30%; display: flex; align-items: flex-end; padding: 8px 10px; }
.tbody { padding: 10px 12px; display: flex; flex-direction: column; gap: 3px; }
.tbody b { font-size: 14px; line-height: 1.2; }
</style>
