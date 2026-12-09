<script setup lang="ts">
// Colección para 3.000+ cartas: totales, avance de la carga desde fotos, pestañas, filtros y 50 por página.
useHead({ title: 'Colección' })
const route = useRoute()
const router = useRouter()
const { data: me } = useMe()

const TABS = [
  { key: 'libres', label: 'Libres' }, { key: 'en_mazos', label: 'En mazos' }, { key: 'todas', label: 'Todas' },
  { key: 'repetidas', label: 'Repetidas' }, { key: 'sirven', label: 'Le sirven a un mazo' }, { key: 'historial', label: 'Historial' },
]
const ROLE_OPTS = [['', 'Todas'], ['ramp', 'Ramp'], ['robo', 'Robo'], ['removal', 'Removal'], ['wipes', 'Wipes'], ['proteccion', 'Protección'], ['tutores', 'Tutores'], ['ninguna', 'Sin función']]
const TYPE_OPTS = [['', 'Todos'], ['criatura', 'Criatura'], ['instantaneo', 'Instantáneo'], ['conjuro', 'Conjuro'], ['artefacto', 'Artefacto'], ['encantamiento', 'Encantamiento'], ['planeswalker', 'Planeswalker'], ['tierra', 'Tierra'], ['legendaria', 'Legendaria'], ['batalla', 'Batalla']]
const COLORS = ['W', 'U', 'B', 'R', 'G', 'C']
const ROLE_LABEL: Record<string, string> = { ramp: 'Ramp', robo: 'Robo', removal: 'Removal', wipes: 'Wipes', proteccion: 'Protección', tutores: 'Tutores', counters: 'Counters' }
const COLOR_NAME: Record<string, string> = { W: 'Blanco', U: 'Azul', B: 'Negro', R: 'Rojo', G: 'Verde', C: 'Incoloro' }

// El estado vive en la URL: se puede volver atrás y compartir
const state = computed(() => ({
  tab: String(route.query.tab ?? 'libres'), q: String(route.query.q ?? ''), color: String(route.query.color ?? ''),
  role: String(route.query.role ?? ''), type: String(route.query.type ?? ''), sort: String(route.query.sort ?? 'precio'), page: Number(route.query.page ?? 1),
}))
function setQ(patch: Record<string, string | number>) {
  const next: Record<string, any> = { ...route.query, ...patch }
  if (!('page' in patch)) next.page = 1
  for (const k of Object.keys(next)) if (next[k] === '' || (k === 'page' && Number(next[k]) === 1) || (k === 'tab' && next[k] === 'libres') || (k === 'sort' && next[k] === 'precio')) delete next[k]
  router.replace({ query: next })
}
const search = ref(state.value.q)
watch(() => state.value.q, v => { search.value = v })

const { data, refresh, pending } = await useApi('/api/collection', {
  query: computed(() => state.value), watch: [state],
  default: () => ({ tab: 'libres', stats: { free: 0, inDecks: 0, total: 0, valueFreeClp: null, decks: 0, loaded: 0, target: 3000 }, counts: {} as Record<string, number>, lotes: [] as any[], page: 1, pages: 1, total: 0, rows: [] as any[], log: [] as any[] }),
})

const err = ref('')
const busy = ref('')
async function step(name: string, current: number, d: number) {
  err.value = ''; busy.value = name
  try { await adminCall('/api/admin/inventory', { method: 'PUT', body: { card: name, freeQty: Math.max(0, current + d) } }); await refresh() } catch (e: any) { err.value = e.message } finally { busy.value = '' }
}
// Modal de carta (el mismo de los mazos)
const modalList = ref<any[]>([]), modalIdx = ref(-1)
function openCard(list: any[], i: number) { modalList.value = list; modalIdx.value = i }

// ¿Dónde está una carta?
const where = ref('')
const { data: found, pending: finding } = useApi('/api/cards/find', { query: { q: where }, watch: [where], immediate: false, default: () => ({ results: [] as any[] }) })
const fmtN = (n: number) => new Intl.NumberFormat('es-CL').format(n)
const fmtClp = (n: number | null) => n == null ? '—' : '$' + new Intl.NumberFormat('es-CL').format(n)
const pct = computed(() => Math.min(100, Math.round((data.value.stats.loaded / (data.value.stats.target || 1)) * 100)))
const short = (d: string) => d.split(',')[0]
const LOG_KIND: Record<string, string> = { lote: 'Lote agregado', deshacer: 'Lote deshecho', manual: 'Cambio a mano' }
const fmtDate = (s: string) => new Date(s).toLocaleString('es-CL', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
</script>

<template>
  <main class="wrap">
    <div class="top">
      <h1>Colección</h1>
      <div class="load">
        <div class="between code"><span>Carga desde fotos</span><span>{{ fmtN(data.stats.loaded) }} / ~{{ fmtN(data.stats.target) }}</span></div>
        <div class="lbar" role="progressbar" :aria-valuenow="pct" aria-valuemin="0" aria-valuemax="100" aria-label="Avance de la carga desde fotos"><span :style="{ width: pct + '%' }" /></div>
        <div v-for="l in data.lotes" :key="l.id" class="lrow">
          <span class="small"><b>{{ l.label }}</b> · {{ l.cards }} cartas{{ l.doubts ? ` · ${l.doubts} por revisar` : '' }}</span>
          <NuxtLink :to="`/lotes/${l.id}`" class="btn primary small">Revisar</NuxtLink>
        </div>
        <p v-if="!data.lotes.length" class="small muted">Mándame fotos de tus cartas en el chat: las dejo aquí como un lote para que lo revises.</p>
      </div>
    </div>

    <div class="stats">
      <div><b class="big">{{ fmtN(data.stats.total) }}</b><span class="code muted">cartas en total</span></div>
      <div><b class="big acc">{{ fmtN(data.stats.free) }}</b><span class="code muted">copias libres</span></div>
      <div><b class="big">{{ fmtN(data.stats.inDecks) }}</b><span class="code muted">en tus {{ data.stats.decks }} mazos</span></div>
      <div><b class="big">{{ fmtClp(data.stats.valueFreeClp) }}</b><span class="code muted">valor de las libres</span></div>
    </div>

    <section class="where">
      <label class="field">
        <span class="code muted">¿Dónde está una carta?</span>
        <input v-model.lazy="where" type="search" placeholder="Escribe el nombre y presiona Enter" autocomplete="off">
      </label>
      <div v-if="where && found.results.length" class="card wres">
        <div v-for="(c, i) in found.results" :key="c.name" class="wrow">
          <button type="button" class="nameb" :aria-label="`Ver ${c.name} en grande`" @click="openCard(found.results, i)"><b>{{ c.name }}</b></button>
          <span class="small muted">
            <NuxtLink v-for="d in c.decks" :key="d.id" :to="`/mazos/${d.id}`" class="dk">{{ short(d.name) }}</NuxtLink>
            <template v-if="c.free">{{ c.decks.length ? '· ' : '' }}{{ c.free }} libre{{ c.free > 1 ? 's' : '' }}</template>
          </span>
        </div>
      </div>
      <p v-else-if="where && !finding" class="muted small">No está en ningún mazo ni en tus copias libres registradas.</p>
    </section>

    <nav class="tabs" aria-label="Vistas de la colección">
      <button v-for="t in TABS" :key="t.key" type="button" :class="{ on: state.tab === t.key }" :aria-current="state.tab === t.key ? 'page' : undefined" @click="setQ({ tab: t.key })">
        {{ t.label }} <span class="muted">{{ fmtN(data.counts[t.key] ?? 0) }}</span>
      </button>
    </nav>

    <template v-if="state.tab !== 'historial'">
      <div class="filters">
        <form class="search" role="search" @submit.prevent="setQ({ q: search })">
          <input v-model="search" type="search" placeholder="Buscar carta, tipo o texto…" aria-label="Buscar en la colección">
          <button class="btn" type="submit">Buscar</button>
        </form>
        <div class="row colors" role="group" aria-label="Color">
          <span class="code muted">Color</span>
          <button v-for="c in COLORS" :key="c" type="button" class="cbtn" :class="[c, { on: state.color === c }]" :aria-pressed="state.color === c" :title="COLOR_NAME[c]" :aria-label="COLOR_NAME[c]" @click="setQ({ color: state.color === c ? '' : c })" />
          <label class="code sortl">Orden
            <select :value="state.sort" @change="setQ({ sort: ($event.target as HTMLSelectElement).value })">
              <option value="precio">Precio ↓</option><option value="nombre">Nombre</option><option value="cantidad">Cantidad libre</option>
            </select>
          </label>
        </div>
      </div>
      <div class="roles" role="group" aria-label="Función">
        <span class="code muted">Función</span>
        <button v-for="[k, l] in ROLE_OPTS" :key="k" type="button" class="rbtn" :class="{ on: state.role === k }" :aria-pressed="state.role === k" @click="setQ({ role: k })">{{ l }}</button>
      </div>
      <div class="roles" role="group" aria-label="Tipo de carta">
        <span class="code muted">Tipo</span>
        <button v-for="[k, l] in TYPE_OPTS" :key="k" type="button" class="rbtn" :class="{ on: state.type === k }" :aria-pressed="state.type === k" @click="setQ({ type: k })">{{ l }}</button>
      </div>
      <p v-if="err" class="note err" role="alert">{{ err }}</p>
      <p class="code muted meta">{{ fmtN(data.total) }} cartas{{ data.pages > 1 ? ` · página ${data.page} de ${data.pages}` : '' }}{{ pending ? ' · cargando…' : '' }}</p>

      <div class="card desk"><div class="scroll"><table>
        <thead><tr><th /><th>Carta</th><th>Color</th><th>Función</th><th>Libres</th><th>En mazos</th><th class="r">Precio</th><th>Le sirve a</th></tr></thead>
        <tbody>
          <tr v-for="(c, i) in data.rows" :key="c.name">
            <td class="th"><button type="button" class="gopen" :aria-label="`Ver ${c.name} en grande`" @click="openCard(data.rows, i)"><img v-if="c.oracleId" :src="`/img/small/${c.oracleId}`" :alt="''" loading="lazy" width="34" height="47"><span v-else class="ph" /></button></td>
            <td><button type="button" class="nameb" :aria-label="`Ver ${c.name} en grande`" @click="openCard(data.rows, i)"><b>{{ c.name }}</b></button><br><span class="small muted">{{ (c.type ?? 'Sin datos aún').split('—')[0] }}</span></td>
            <td><ManaPips :identity="c.colors" :size="12" /></td>
            <td><span v-for="r in c.roles" :key="r" class="chip">{{ ROLE_LABEL[r] ?? r }}</span><span v-if="!c.roles.length" class="muted small">—</span></td>
            <td>
              <span v-if="me?.admin" class="stepper" role="group" :aria-label="`Copias libres de ${c.name}`">
                <button type="button" class="obtn" :disabled="!c.free || busy === c.name" :aria-label="`Una copia libre menos de ${c.name}`" @click="step(c.name, c.free, -1)">−</button>
                <b class="num">{{ c.free }}</b>
                <button type="button" class="obtn" :disabled="busy === c.name" :aria-label="`Una copia libre más de ${c.name}`" @click="step(c.name, c.free, 1)">+</button>
              </span>
              <b v-else class="num">{{ c.free }}</b>
            </td>
            <td class="small"><NuxtLink v-for="d in c.decks" :key="d.id" :to="`/mazos/${d.id}`" class="dk">{{ short(d.name) }}</NuxtLink><span v-if="!c.decks.length" class="muted">—</span></td>
            <td class="r num">{{ fmtClp(c.clp) }}</td>
            <td><NuxtLink v-for="s in c.serves" :key="s.deckId" :to="`/sugerencias`" class="chip ok">{{ short(s.deck) }} +{{ Math.round(s.gain) }}</NuxtLink><span v-if="!c.serves.length" class="muted small">—</span></td>
          </tr>
        </tbody>
      </table></div></div>

      <div class="mob">
        <div v-for="(c, i) in data.rows" :key="c.name" class="mrow">
          <button type="button" class="gopen" :aria-label="`Ver ${c.name} en grande`" @click="openCard(data.rows, i)"><img v-if="c.oracleId" :src="`/img/small/${c.oracleId}`" alt="" loading="lazy" width="34" height="47"><span v-else class="ph" /></button>
          <div class="mmain">
            <button type="button" class="nameb" @click="openCard(data.rows, i)"><b>{{ c.name }}</b></button>
            <div class="mtags"><span v-for="r in c.roles" :key="r" class="chip">{{ ROLE_LABEL[r] ?? r }}</span><span v-for="s in c.serves.slice(0, 1)" :key="s.deckId" class="chip ok">{{ short(s.deck) }} +{{ Math.round(s.gain) }}</span></div>
            <span class="small muted">{{ fmtClp(c.clp) }}{{ c.decks.length ? ' · en ' + c.decks.map((d: any) => short(d.name)).join(', ') : '' }}</span>
          </div>
          <span v-if="me?.admin" class="stepper" role="group" :aria-label="`Copias libres de ${c.name}`">
            <button type="button" class="obtn" :disabled="!c.free || busy === c.name" :aria-label="`Una menos de ${c.name}`" @click="step(c.name, c.free, -1)">−</button>
            <b class="num">{{ c.free }}</b>
            <button type="button" class="obtn" :disabled="busy === c.name" :aria-label="`Una más de ${c.name}`" @click="step(c.name, c.free, 1)">+</button>
          </span>
          <b v-else class="num">{{ c.free }}</b>
        </div>
      </div>
      <p v-if="!data.rows.length && !pending" class="note">Nada con estos filtros.</p>
    </template>

    <div v-else class="card">
      <p v-if="!data.log.length" class="small muted">Aún no hay cambios registrados. Aquí quedan los lotes que agregues y los cambios a mano.</p>
      <div v-for="l in data.log" :key="l.id" class="logrow">
        <span class="code muted">{{ fmtDate(l.created_at) }}</span>
        <span><b>{{ LOG_KIND[l.kind] ?? l.kind }}</b> · {{ l.card_name ?? l.note }}</span>
        <span class="num" :class="l.delta >= 0 ? 'good' : 'bad'">{{ l.delta >= 0 ? '+' : '' }}{{ l.delta }}</span>
        <NuxtLink v-if="l.batch_id" :to="`/lotes/${l.batch_id}`" class="small">Ver lote</NuxtLink><span v-else />
      </div>
    </div>

    <CardByName v-model:index="modalIdx" :list="modalList" />

    <nav v-if="data.pages > 1" class="pager" aria-label="Páginas">
      <button type="button" class="btn link" :disabled="state.page <= 1" @click="setQ({ page: state.page - 1 })">← Anterior</button>
      <span class="code">Página {{ data.page }} de {{ data.pages }}</span>
      <button type="button" class="btn link" :disabled="state.page >= data.pages" @click="setQ({ page: state.page + 1 })">Siguiente →</button>
    </nav>
  </main>
</template>

<style scoped>
.top { display: flex; justify-content: space-between; align-items: flex-end; gap: 24px; flex-wrap: wrap; }
.load { width: min(100%, 440px); display: flex; flex-direction: column; gap: 8px; }
.lbar { height: 10px; background: var(--ln); }
.lbar span { display: block; height: 10px; background: var(--ac); }
.lrow { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
.stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 24px; margin-top: 24px; }
.stats > div { border-top: 1px solid var(--ink); padding-top: 8px; display: flex; flex-direction: column; gap: 4px; }
.big { font-family: var(--display, inherit); font-weight: 850; font-size: clamp(24px, 3vw, 36px); line-height: 1; }
.acc { color: var(--ac); }
.tabs { display: flex; gap: 22px; margin-top: 26px; border-bottom: 1px solid var(--ink); overflow-x: auto; }
.tabs button { all: unset; cursor: pointer; font: 700 13px/1 var(--code); text-transform: uppercase; letter-spacing: .05em; padding: 10px 0; border-bottom: 3px solid transparent; white-space: nowrap; color: var(--mu); }
.tabs button.on { border-color: var(--ink); color: var(--ink); }
.tabs button:focus-visible { outline: 2px solid var(--ac); }
.filters { display: grid; grid-template-columns: 1.3fr 1fr; gap: 18px; margin-top: 18px; align-items: center; }
.search { display: flex; gap: 8px; }
.search input { flex: 1; min-height: 44px; }
.colors { justify-content: flex-end; gap: 8px; align-items: center; flex-wrap: wrap; }
.cbtn { width: 26px; height: 26px; border: 1px solid var(--ink); cursor: pointer; padding: 0; }
.cbtn.W { background: #D9A400 } .cbtn.U { background: #1F3BFF } .cbtn.B { background: #6A2FD6 } .cbtn.R { background: #FF4A1C } .cbtn.G { background: #2FA52A } .cbtn.C { background: #B9B9B2 }
.cbtn.on { outline: 2px solid var(--ink); outline-offset: 2px; }
.sortl { display: flex; gap: 8px; align-items: center; margin-left: 10px; }
.sortl select { min-height: 36px; }
.roles { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; margin-top: 12px; }
.rbtn { flex: none; white-space: nowrap; font: 700 12px/1 var(--code); text-transform: uppercase; letter-spacing: .05em; border: 1px solid var(--ink); background: transparent; color: var(--ink); padding: 8px 10px; cursor: pointer; min-height: 34px; }
.rbtn.on { background: var(--ink); color: var(--bg); }
.meta { margin: 16px 0 8px; }
.where { margin-top: 22px; display: flex; flex-direction: column; gap: 8px; }
.where .field { display: flex; flex-direction: column; gap: 6px; }
.where input { min-height: 44px; }
.wres { padding: 6px 14px; }
.wrow { display: flex; justify-content: space-between; gap: 12px; padding: 8px 0; border-bottom: 1px solid var(--ln); flex-wrap: wrap; }
.wrow:last-child { border-bottom: 0; }
.nameb { all: unset; cursor: zoom-in; text-decoration: underline dotted; text-underline-offset: 3px; }
.nameb:focus-visible, .gopen:focus-visible { outline: 2px solid var(--ac); }
.gopen { all: unset; cursor: zoom-in; display: block; }
.th img, .ph { display: block; width: 34px; height: 47px; border-radius: 3px; background: var(--ln); }
.dk { margin-right: 8px; color: var(--ink); }
.stepper { display: inline-flex; align-items: center; gap: 8px; }
.obtn { font: 700 16px/1 var(--code); border: 1px solid var(--ink); background: transparent; color: var(--ink); min-width: 32px; min-height: 32px; cursor: pointer; }
.obtn:disabled { opacity: .35; cursor: default; }
.num { min-width: 2ch; text-align: center; }
.chip.ok { color: var(--gd); margin-right: 4px; text-decoration: none; }
.logrow { display: grid; grid-template-columns: 150px 1fr auto 80px; gap: 12px; padding: 10px 0; border-bottom: 1px solid var(--ln); align-items: baseline; }
.good { color: var(--gd); } .bad { color: var(--wn); }
.pager { display: flex; justify-content: space-between; align-items: center; margin-top: 16px; }
.mob { display: none; }
@media (max-width: 700px) {
  .stats { grid-template-columns: 1fr 1fr; gap: 14px; }
  .filters { grid-template-columns: 1fr; }
  .colors { justify-content: flex-start; }
  .roles { flex-wrap: nowrap; overflow-x: auto; padding-bottom: 4px; }
  .desk { display: none; }
  .mob { display: block; }
  .mrow { display: grid; grid-template-columns: 34px 1fr auto; gap: 10px; align-items: center; padding: 12px 0; border-bottom: 1px solid var(--ln); }
  .mmain { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
  .mtags { display: flex; gap: 4px; flex-wrap: wrap; }
  .logrow { grid-template-columns: 1fr auto; }
  .logrow > :first-child { grid-column: 1 / -1; }
}
</style>
