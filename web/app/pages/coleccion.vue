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

// Un solo buscador: mientras escribes muestra dónde está cada carta; Enter filtra la lista
const found = ref<any[]>([]), finding = ref(false), sugOpen = ref(false)
let tmr: ReturnType<typeof setTimeout> | undefined
watch(search, (v) => {
  clearTimeout(tmr)
  const t = v.trim()
  if (t.length < 2 || t === state.value.q) { found.value = []; return }
  tmr = setTimeout(async () => {
    finding.value = true
    try { found.value = ((await $fetch('/api/cards/find', { query: { q: t } })) as any).results.slice(0, 8); sugOpen.value = true } catch { found.value = [] } finally { finding.value = false }
  }, 280)
})
function submitSearch() { sugOpen.value = false; found.value = []; setQ({ q: search.value.trim() }) }
function pickFound(i: number) { sugOpen.value = false; openCard(found.value, i) }
function closeSug() { setTimeout(() => { sugOpen.value = false }, 150) }

// Filtros activos como etiquetas
const LBL_ROLE = Object.fromEntries(ROLE_OPTS) as Record<string, string>
const LBL_TYPE = Object.fromEntries(TYPE_OPTS) as Record<string, string>
const SORT_OPTS = [['precio', 'Precio ↓'], ['nombre', 'Nombre'], ['cantidad', 'Cantidad libre']]
const LBL_SORT = Object.fromEntries(SORT_OPTS) as Record<string, string>
const active = computed(() => [
  state.value.q && { k: 'q', label: `«${state.value.q}»` },
  state.value.color && { k: 'color', label: COLOR_NAME[state.value.color] },
  state.value.role && { k: 'role', label: LBL_ROLE[state.value.role] },
  state.value.type && { k: 'type', label: LBL_TYPE[state.value.type] },
].filter(Boolean) as { k: string, label: string }[])
function clearAll() { setQ({ q: '', color: '', role: '', type: '' }) }
// Menús desplegables (uno abierto a la vez) y hoja de filtros en el celular
const menu = ref('')
function toggleMenu(m: string) { menu.value = menu.value === m ? '' : m }
function choose(key: string, v: string) { menu.value = ''; setQ({ [key]: v }) }
function outside(e: MouseEvent) { if (!(e.target as HTMLElement).closest?.('.dd')) menu.value = '' }
if (import.meta.client) { onMounted(() => document.addEventListener('click', outside)); onBeforeUnmount(() => document.removeEventListener('click', outside)) }
const sheet = ref<HTMLDialogElement | null>(null)
const fmtN = (n: number) => new Intl.NumberFormat('es-CL').format(n)
const fmtClp = (n: number | null) => n == null ? '—' : '$' + new Intl.NumberFormat('es-CL').format(n)
const pct = computed(() => Math.min(100, Math.round((data.value.stats.loaded / (data.value.stats.target || 1)) * 100)))
const short = (d: string) => d.split(',')[0]
const LOG_KIND: Record<string, string> = { lote: 'Lote agregado', deshacer: 'Lote deshecho', manual: 'Cambio a mano' }
const fmtDate = (s: string) => new Date(s).toLocaleString('es-CL', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
</script>

<template>
  <main class="wrap">
    <header class="head">
      <h1>Colección</h1>
      <div class="stats">
        <div><b class="big">{{ fmtN(data.stats.total) }}</b><span class="code muted">cartas en total</span></div>
        <div><b class="big acc">{{ fmtN(data.stats.free) }}</b><span class="code muted">copias libres</span></div>
        <div><b class="big">{{ fmtN(data.stats.inDecks) }}</b><span class="code muted">en {{ data.stats.decks }} mazos</span></div>
        <div><b class="big">{{ fmtClp(data.stats.valueFreeClp) }}</b><span class="code muted">valor libres</span></div>
      </div>
    </header>

    <div class="load">
      <span class="code ltit">Carga desde fotos</span>
      <div class="lbar" role="progressbar" :aria-valuenow="pct" aria-valuemin="0" aria-valuemax="100" aria-label="Avance de la carga desde fotos"><span :style="{ width: pct + '%' }" /></div>
      <span class="code">{{ fmtN(data.stats.loaded) }} / ~{{ fmtN(data.stats.target) }}</span>
      <span v-if="!data.lotes.length" class="small muted lhint">Mándame fotos en el chat</span>
      <span v-for="l in data.lotes" :key="l.id" class="lrow">
        <span class="small"><b>{{ l.label }}</b> · {{ l.cards }} cartas{{ l.doubts ? ` · ${l.doubts} por revisar` : '' }}</span>
        <NuxtLink :to="`/lotes/${l.id}`" class="btn primary small">Revisar</NuxtLink>
      </span>
    </div>

    <div class="sbox">
      <form class="search" role="search" @submit.prevent="submitSearch">
        <input v-model="search" type="search" placeholder="Busca una carta, tipo o texto…" aria-label="Buscar carta, tipo o texto" autocomplete="off"
          :aria-expanded="sugOpen && found.length > 0" aria-controls="sugs" @focus="sugOpen = true" @blur="closeSug" @keydown.esc="sugOpen = false">
        <button class="btn" type="submit">Buscar</button>
      </form>
      <div v-if="sugOpen && search.trim().length > 1 && search.trim() !== state.q && (found.length || finding)" id="sugs" class="sugs" role="listbox">
        <button v-for="(c, i) in found" :key="c.name" type="button" class="sug" role="option" @mousedown.prevent @click="pickFound(i)">
          <b>{{ c.name }}</b>
          <span class="small muted">{{ [...c.decks.map((d: any) => short(d.name)), c.free ? `${c.free} libre${c.free > 1 ? 's' : ''}` : ''].filter(Boolean).join(' · ') }}</span>
        </button>
        <p v-if="finding && !found.length" class="sug small muted">Buscando…</p>
        <button type="button" class="sug code enter" @mousedown.prevent @click="submitSearch">Enter: filtrar la lista por «{{ search.trim() }}» →</button>
      </div>
    </div>

    <nav class="tabs" aria-label="Vistas de la colección">
      <button v-for="t in TABS" :key="t.key" type="button" :class="{ on: state.tab === t.key }" :aria-current="state.tab === t.key ? 'page' : undefined" @click="setQ({ tab: t.key })">
        {{ t.label }} <span class="muted">{{ fmtN(data.counts[t.key] ?? 0) }}</span>
      </button>
    </nav>

    <template v-if="state.tab !== 'historial'">
      <div class="fbar">
        <span class="code muted">Color</span>
        <span class="row colors" role="group" aria-label="Color">
          <button v-for="c in COLORS" :key="c" type="button" class="cbtn" :class="[c, { on: state.color === c }]" :aria-pressed="state.color === c" :title="COLOR_NAME[c]" :aria-label="COLOR_NAME[c]" @click="setQ({ color: state.color === c ? '' : c })" />
        </span>
        <div class="dd">
          <button type="button" class="ddb" :class="{ on: state.role }" :aria-expanded="menu === 'role'" @click="toggleMenu('role')">Función: <b>{{ LBL_ROLE[state.role] }}</b> ▾</button>
          <div v-if="menu === 'role'" class="ddm" role="menu"><button v-for="[k, l] in ROLE_OPTS" :key="k" type="button" role="menuitemradio" :aria-checked="state.role === k" :class="{ on: state.role === k }" @click="choose('role', k!)">{{ l }}</button></div>
        </div>
        <div class="dd">
          <button type="button" class="ddb" :class="{ on: state.type }" :aria-expanded="menu === 'type'" @click="toggleMenu('type')">Tipo: <b>{{ LBL_TYPE[state.type] }}</b> ▾</button>
          <div v-if="menu === 'type'" class="ddm" role="menu"><button v-for="[k, l] in TYPE_OPTS" :key="k" type="button" role="menuitemradio" :aria-checked="state.type === k" :class="{ on: state.type === k }" @click="choose('type', k!)">{{ l }}</button></div>
        </div>
        <div class="dd sortdd">
          <button type="button" class="ddb" :aria-expanded="menu === 'sort'" @click="toggleMenu('sort')">Orden: <b>{{ LBL_SORT[state.sort] }}</b> ▾</button>
          <div v-if="menu === 'sort'" class="ddm right" role="menu"><button v-for="[k, l] in SORT_OPTS" :key="k" type="button" role="menuitemradio" :aria-checked="state.sort === k" :class="{ on: state.sort === k }" @click="choose('sort', k!)">{{ l }}</button></div>
        </div>
      </div>
      <div class="fmob">
        <button type="button" class="ddb" :class="{ on: active.length }" @click="sheet?.showModal()">Filtros{{ active.length ? ` · ${active.length}` : '' }} ▾</button>
        <span class="code muted small">{{ fmtN(data.total) }} · {{ LBL_SORT[state.sort] }}</span>
      </div>
      <div v-if="active.length" class="actives">
        <button v-for="a in active" :key="a.k" type="button" class="chip x" :aria-label="`Quitar filtro ${a.label}`" @click="setQ({ [a.k]: '' })">{{ a.label }} ✕</button>
        <button type="button" class="btn link small" @click="clearAll">Limpiar</button>
      </div>
      <p v-if="err" class="note err" role="alert">{{ err }}</p>
      <div class="between meta">
        <span class="code muted">{{ fmtN(data.total) }} cartas{{ data.pages > 1 ? ` · página ${data.page} de ${data.pages}` : '' }}{{ pending ? ' · cargando…' : '' }}</span>
        <span class="code muted hint">Toca una carta para verla en grande</span>
      </div>

      <div class="card desk"><div class="scroll"><table>
        <thead><tr><th /><th>Carta</th><th>Función</th><th>Libres</th><th>En mazos</th><th>Le sirve a</th><th class="r">Precio</th></tr></thead>
        <tbody>
          <tr v-for="(c, i) in data.rows" :key="c.name">
            <td class="th"><button type="button" class="gopen" :aria-label="`Ver ${c.name} en grande`" @click="openCard(data.rows, i)"><img v-if="c.oracleId" :src="`/img/small/${c.oracleId}`" :alt="''" loading="lazy" width="34" height="47"><span v-else class="ph" /></button></td>
            <td><button type="button" class="nameb" :aria-label="`Ver ${c.name} en grande`" @click="openCard(data.rows, i)"><b>{{ c.name }}</b></button>
              <div class="tline small muted"><span>{{ (c.type ?? 'Sin datos aún').split('—')[0] }}</span><ManaPips v-if="c.colors" :identity="c.colors" :size="10" /><span v-else-if="c.type">· incolora</span></div></td>
            <td class="wf"><span v-for="r in c.roles" :key="r" class="chip">{{ ROLE_LABEL[r] ?? r }}</span><span v-if="!c.roles.length" class="muted small">—</span></td>
            <td class="wl">
              <span v-if="me?.admin" class="stepper" role="group" :aria-label="`Copias libres de ${c.name}`">
                <button type="button" class="obtn" :disabled="!c.free || busy === c.name" :aria-label="`Una copia libre menos de ${c.name}`" @click="step(c.name, c.free, -1)">−</button>
                <b class="num">{{ c.free }}</b>
                <button type="button" class="obtn" :disabled="busy === c.name" :aria-label="`Una copia libre más de ${c.name}`" @click="step(c.name, c.free, 1)">+</button>
              </span>
              <b v-else class="num">{{ c.free }}</b>
            </td>
            <td class="small wd"><NuxtLink v-for="d in c.decks" :key="d.id" :to="`/mazos/${d.id}`" class="dk">{{ short(d.name) }}</NuxtLink><span v-if="!c.decks.length" class="muted">—</span></td>
            <td class="ws"><NuxtLink v-for="s in c.serves" :key="s.deckId" :to="`/sugerencias`" class="chip ok">{{ short(s.deck) }} +{{ Math.round(s.gain) }}</NuxtLink><span v-if="!c.serves.length" class="muted small">—</span></td>
            <td class="r num wp">{{ fmtClp(c.clp) }}</td>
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

    <dialog ref="sheet" class="sheet" aria-label="Filtros" @click="($event.target === sheet) && sheet?.close()">
      <div class="between"><b class="h">Filtros</b><button type="button" class="btn link small" @click="clearAll(); sheet?.close()">Limpiar</button></div>
      <p class="code muted">Color</p>
      <div class="row colors"><button v-for="c in COLORS" :key="c" type="button" class="cbtn" :class="[c, { on: state.color === c }]" :aria-pressed="state.color === c" :aria-label="COLOR_NAME[c]" @click="setQ({ color: state.color === c ? '' : c })" /></div>
      <p class="code muted">Función</p>
      <div class="opts"><button v-for="[k, l] in ROLE_OPTS" :key="k" type="button" class="rbtn" :class="{ on: state.role === k }" :aria-pressed="state.role === k" @click="setQ({ role: k! })">{{ l }}</button></div>
      <p class="code muted">Tipo</p>
      <div class="opts"><button v-for="[k, l] in TYPE_OPTS" :key="k" type="button" class="rbtn" :class="{ on: state.type === k }" :aria-pressed="state.type === k" @click="setQ({ type: k! })">{{ l }}</button></div>
      <p class="code muted">Orden</p>
      <div class="opts"><button v-for="[k, l] in SORT_OPTS" :key="k" type="button" class="rbtn" :class="{ on: state.sort === k }" :aria-pressed="state.sort === k" @click="setQ({ sort: k! })">{{ l }}</button></div>
      <button type="button" class="btn primary full" @click="sheet?.close()">Ver {{ fmtN(data.total) }} cartas</button>
    </dialog>

    <CardByName v-model:index="modalIdx" :list="modalList" />


    <nav v-if="data.pages > 1" class="pager" aria-label="Páginas">
      <button type="button" class="btn link" :disabled="state.page <= 1" @click="setQ({ page: state.page - 1 })">← Anterior</button>
      <span class="code">Página {{ data.page }} de {{ data.pages }}</span>
      <button type="button" class="btn link" :disabled="state.page >= data.pages" @click="setQ({ page: state.page + 1 })">Siguiente →</button>
    </nav>
  </main>
</template>

<style scoped>
.head { display: grid; grid-template-columns: 1fr auto; align-items: end; gap: 40px; padding-bottom: 18px; border-bottom: 1px solid var(--ink); }
.head h1 { margin: 0; }
.stats { display: grid; grid-template-columns: repeat(4, auto); gap: 44px; }
.stats > div { display: flex; flex-direction: column; gap: 6px; }
.big { font-family: var(--display, inherit); font-weight: 850; font-size: clamp(22px, 2.6vw, 32px); line-height: 1; }
.acc { color: var(--ac); }
.load { display: grid; grid-template-columns: auto 1fr auto auto; gap: 16px; align-items: center; padding: 12px 0; border-bottom: 1px solid var(--ln); }
.lbar { height: 6px; background: var(--ln); }
.lbar span { display: block; height: 6px; background: var(--ac); }
.lrow { display: inline-flex; gap: 10px; align-items: center; }
.sbox { position: relative; margin-top: 24px; }
.search { display: flex; gap: 8px; }
.search input { flex: 1; min-height: 46px; font-size: 16px; }
.sugs { position: absolute; z-index: 20; left: 0; right: 0; top: calc(100% - 1px); border: 1px solid var(--ink); background: var(--bg); box-shadow: 6px 6px 0 var(--ink); }
.sug { all: unset; box-sizing: border-box; display: flex; justify-content: space-between; gap: 12px; width: 100%; padding: 10px 14px; border-bottom: 1px solid var(--ln); cursor: pointer; margin: 0; }
.sug:hover, .sug:focus-visible { background: var(--ln); }
.sug.enter { color: var(--ac); border-bottom: 0; }
.tabs { display: flex; gap: 26px; margin-top: 24px; border-bottom: 1px solid var(--ink); overflow-x: auto; }
.tabs button { all: unset; cursor: pointer; font: 700 13px/1 var(--code); text-transform: uppercase; letter-spacing: .05em; padding: 10px 0; border-bottom: 3px solid transparent; white-space: nowrap; color: var(--mu); }
.tabs button.on { border-color: var(--ink); color: var(--ink); }
.tabs button:focus-visible { outline: 2px solid var(--ac); }
.fbar { display: flex; gap: 10px; align-items: center; margin-top: 16px; flex-wrap: wrap; }
.colors { gap: 6px; align-items: center; margin-right: 12px; }
.cbtn { width: 24px; height: 24px; border: 1px solid var(--ink); cursor: pointer; padding: 0; }
.cbtn.W { background: #D9A400 } .cbtn.U { background: #1F3BFF } .cbtn.B { background: #6A2FD6 } .cbtn.R { background: #FF4A1C } .cbtn.G { background: #2FA52A } .cbtn.C { background: #B9B9B2 }
.cbtn.on { outline: 2px solid var(--ink); outline-offset: 2px; }
.dd { position: relative; }
.sortdd { margin-left: auto; }
.ddb { font: 700 12px/1 var(--code); text-transform: uppercase; letter-spacing: .05em; border: 1px solid var(--ink); background: transparent; color: var(--ink); padding: 10px 12px; cursor: pointer; min-height: 38px; white-space: nowrap; }
.ddb.on { background: var(--ink); color: var(--bg); }
.ddm { position: absolute; z-index: 20; top: calc(100% + 6px); left: 0; min-width: 220px; border: 1px solid var(--ink); background: var(--bg); box-shadow: 6px 6px 0 var(--ink); display: flex; flex-direction: column; }
.ddm.right { left: auto; right: 0; }
.ddm button { all: unset; cursor: pointer; padding: 9px 12px; font-size: 14px; }
.ddm button:hover, .ddm button:focus-visible { background: var(--ln); }
.ddm button.on { background: var(--ink); color: var(--bg); }
.fmob { display: none; }
.actives { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-top: 12px; }
.chip.x { cursor: pointer; background: transparent; }
.meta { margin: 16px 0 8px; }
.rbtn { flex: none; white-space: nowrap; font: 700 12px/1 var(--code); text-transform: uppercase; letter-spacing: .05em; border: 1px solid var(--ink); background: transparent; color: var(--ink); padding: 8px 10px; cursor: pointer; min-height: 34px; }
.rbtn.on { background: var(--ink); color: var(--bg); }
.th img, .ph { display: block; width: 34px; height: 47px; border-radius: 3px; background: var(--ln); }
.tline { display: flex; gap: 6px; align-items: center; margin-top: 2px; }
.wf { width: 140px; } .wl { width: 120px; } .wd { width: 170px; } .ws { width: 170px; } .wp { width: 100px; }
.r { text-align: right; }
.dk { margin-right: 8px; color: var(--ink); }
.stepper { display: inline-flex; align-items: center; gap: 8px; }
.obtn { font: 700 16px/1 var(--code); border: 1px solid var(--ink); background: transparent; color: var(--ink); min-width: 32px; min-height: 32px; cursor: pointer; }
.obtn:disabled { opacity: .35; cursor: default; }
.num { min-width: 2ch; text-align: center; }
.r.num { text-align: right; }
.chip.ok { color: var(--gd); margin-right: 4px; text-decoration: none; }
.nameb { all: unset; cursor: zoom-in; text-decoration: underline dotted; text-underline-offset: 3px; }
.nameb:focus-visible, .gopen:focus-visible { outline: 2px solid var(--ac); }
.gopen { all: unset; cursor: zoom-in; display: block; }
.logrow { display: grid; grid-template-columns: 150px 1fr auto 80px; gap: 12px; padding: 10px 0; border-bottom: 1px solid var(--ln); align-items: baseline; }
.good { color: var(--gd); } .bad { color: var(--wn); }
.pager { display: flex; justify-content: space-between; align-items: center; margin-top: 16px; }
.sheet { border: 0; border-top: 2px solid var(--ink); background: var(--bg); color: var(--ink); margin: auto 0 0; width: 100%; max-width: 100%; max-height: 88vh; padding: 18px 16px 20px; box-sizing: border-box; }
.sheet::backdrop { background: rgba(20, 20, 20, .5); }
.sheet .h { font-size: 22px; }
.sheet p { margin: 16px 0 8px; }
.opts { display: flex; gap: 6px; flex-wrap: wrap; }
.full { display: block; width: 100%; margin-top: 20px; text-align: center; }
.mob { display: none; }
@media (max-width: 900px) {
  .head { grid-template-columns: 1fr; gap: 14px; }
  .stats { justify-content: space-between; gap: 12px; }
}
@media (max-width: 700px) {
  .stats { grid-template-columns: 1fr 1fr; gap: 14px 20px; }
  .big { font-size: 22px; }
  .stats .code { font-size: 10px; }
  .load { grid-template-columns: 1fr auto; }
  .ltit, .lhint { display: none; }
  .lrow { grid-column: 1 / -1; justify-content: space-between; }
  .fbar, .hint { display: none; }
  .fmob { display: flex; justify-content: space-between; align-items: center; margin-top: 12px; }
  .desk { display: none; }
  .mob { display: block; }
  .mrow { display: grid; grid-template-columns: 34px 1fr auto; gap: 10px; align-items: center; padding: 12px 0; border-bottom: 1px solid var(--ln); }
  .mmain { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
  .mtags { display: flex; gap: 4px; flex-wrap: wrap; }
  .logrow { grid-template-columns: 1fr auto; }
  .logrow > :first-child { grid-column: 1 / -1; }
}
</style>
