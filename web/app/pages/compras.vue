<script setup lang="ts">
import { TYPE_WORDS, TYPE_LABEL, COLOR_NAME, typeKeys, matchItem, groupItems } from '~/utils/compras'
useHead({ title: 'Compras' })
const { data: me } = useMe()
const [{ data, refresh }, { data: news, refresh: refreshNews }] = await Promise.all([
  useApi('/api/shopping', { default: () => ({ items: [] as any[], pendingClp: 0, counts: {} as Record<string, number>, totalClp: 0, totalUsd: 0, withoutPrice: 0, building: [] as any[], fx: null }) }),
  useApi('/api/news', { default: () => ({ newCards: [] as any[], drops: [] as any[] }) }),
])
async function addNew(name: string, deckId: number) {
  if (!me.value?.admin) return navigateTo({ path: '/editar', query: { volver: '/compras' } })
  err.value = ''
  try { await adminCall('/api/admin/wishlist', { body: { card: name, deckId, note: 'Carta nueva' } }); await Promise.all([refresh(), refreshNews()]) } catch (e: any) { err.value = e.message }
}
async function dislikeNew(name: string) {
  if (!me.value?.admin) return navigateTo({ path: '/editar', query: { volver: '/compras' } })
  err.value = ''
  try { await adminCall('/api/admin/prefs', { method: 'PUT', body: { card: name, pref: 'no_me_gusta' } }); await refreshNews() } catch (e: any) { err.value = e.message }
}
const route = useRoute()
const router = useRouter()
const str = (v: unknown) => (Array.isArray(v) ? String(v[0] ?? '') : String(v ?? ''))
// El estado de filtros vive en la URL: se puede volver atrás y compartir
const state = computed(() => ({
  estado: str(route.query.estado),
  orden: str(route.query.orden) === 'precio' ? 'precio' : 'mazo',
  color: str(route.query.color).split('').filter(c => 'WUBRGC'.includes(c)),
  type: str(route.query.tipo).split(',').filter(k => TYPE_WORDS[k]),
  deck: route.query.mazo ? Number(str(route.query.mazo)) || null : null,
  q: str(route.query.q),
}))
function setQ(patch: Record<string, string>) {
  const next: Record<string, any> = { ...route.query, ...patch }
  for (const k of Object.keys(next)) if (next[k] === '' || (k === 'orden' && next[k] === 'mazo')) delete next[k]
  router.replace({ query: next })
}
const toggle = (list: string[], v: string) => (list.includes(v) ? list.filter(x => x !== v) : [...list, v])
const fopen = ref(false)
const short = (n: string | null) => (n ? n.split(',')[0] : '')
const STATES = [['pendiente', 'Por comprar'], ['comprada', 'Comprada'], ['en_camino', 'En camino'], ['llego', 'Llegó']] as const
const STATE_COLOR: Record<string, string> = { pendiente: 'var(--ink)', comprada: 'var(--ac)', en_camino: 'var(--ac)', llego: 'var(--gd)' }
const items = computed<any[]>(() => data.value.items)
const filter = computed(() => ({ color: state.value.color, type: state.value.type, deck: state.value.deck, q: state.value.q.trim() }))
const shown = computed(() => items.value.filter(i => matchItem(i, filter.value) && (!state.value.estado || i.status === state.value.estado)))
const groups = computed(() => groupItems(shown.value, state.value.orden === 'mazo'))
const flat = computed(() => groups.value.flatMap(g => g.rows))
const flatIdx = computed(() => new Map(flat.value.map((r, n) => [r.name, n])))
const maxClp = computed(() => Math.max(1, ...items.value.map(i => i.clp ?? 0)))
const missing = computed(() => new Map<number, number>((data.value.building as any[]).map(b => [b.id, b.missing])))
const typeOpts = computed(() => Object.keys(TYPE_WORDS).map(k => ({ k, n: items.value.filter(i => typeKeys(i.type).includes(k)).length })).filter(t => t.n))
const deckOpts = computed(() => [...new Map(items.value.filter(i => i.deckId != null).map(i => [i.deckId, short(i.deck)])).entries()].sort((a, b) => String(a[1]).localeCompare(String(b[1]))))
const nActive = computed(() => state.value.color.length + state.value.type.length + (state.value.deck != null ? 1 : 0) + (state.value.q.trim() ? 1 : 0))
const totalCount = computed(() => items.value.length)
const segs = computed(() => STATES.map(([k]) => ({ k, n: data.value.counts[k] ?? 0 })))
const stepIdx = (st: string) => STATES.findIndex(s => s[0] === st)
const modalList = ref<any[]>([]), modalIdx = ref(-1)
function openCard(list: any[], i: number) { modalList.value = list; modalIdx.value = i }
const inList = computed(() => new Set(data.value.items.map((i: any) => i.name)))
const card = ref(''), err = ref('')
async function add() {
  err.value = ''
  try { await adminCall('/api/admin/wishlist', { body: { card: card.value } }); card.value = ''; await refresh() } catch (e: any) { err.value = e.message }
}
async function setStatus(name: string, status: string) {
  err.value = ''
  if (!me.value?.admin) return
  try { await adminCall('/api/admin/wishlist', { body: { card: name, status } }); await refresh() } catch (e: any) { err.value = e.message }
}
async function remove(name: string) {
  err.value = ''
  try { await adminCall('/api/admin/wishlist', { body: { card: name, remove: true } }); await refresh() } catch (e: any) { err.value = e.message }
}
</script>

<template>
  <main class="wrap" style="max-width: 1100px">
    <div class="head">
      <h1>Compras</h1>
      <div class="pend"><span class="code muted">Falta comprar</span><b>{{ fmtClp(data.pendingClp) }}</b></div>
    </div>
    <div class="seg" role="img" :aria-label="`Reparto de ${totalCount} cartas por estado`"><span v-for="s in segs" :key="s.k" :class="`s-${s.k}`" :style="{ flex: `${s.n} 1 0` }" /></div>
    <nav class="stabs" aria-label="Estado de las cartas">
      <button type="button" :class="{ on: !state.estado }" :aria-pressed="!state.estado" @click="setQ({ estado: '' })"><b class="num">{{ totalCount }}</b><span class="code muted">Todas</span></button>
      <button v-for="[k, l] in STATES" :key="k" type="button" :class="{ on: state.estado === k }" :aria-pressed="state.estado === k" @click="setQ({ estado: state.estado === k ? '' : k })"><b class="num" :style="{ color: data.counts[k] ? STATE_COLOR[k] : 'var(--mu)' }">{{ data.counts[k] ?? 0 }}</b><span class="code muted">{{ l }}</span></button>
    </nav>
    <p class="small muted">Card Kingdom, impresión más barata no foil, × dólar observado{{ data.fx ? ` del ${fmtDate(data.fx.date)}` : '' }}. No incluye envío ni impuestos.{{ data.withoutPrice ? ` ${data.withoutPrice} carta(s) sin precio todavía.` : '' }}</p>

    <div class="between tbar">
      <div class="osw" role="group" aria-label="Orden de la lista">
        <button type="button" :class="{ on: state.orden === 'mazo' }" :aria-pressed="state.orden === 'mazo'" @click="setQ({ orden: 'mazo' })">Por mazo</button>
        <button type="button" :class="{ on: state.orden === 'precio' }" :aria-pressed="state.orden === 'precio'" @click="setQ({ orden: 'precio' })">Por precio</button>
      </div>
      <form v-if="me?.admin" class="row addf" @submit.prevent="add">
        <input v-model="card" class="add" placeholder="Agregar carta por nombre exacto" aria-label="Carta para agregar">
        <button class="btn primary" type="submit" :disabled="!card.trim()">Agregar</button>
      </form>
    </div>
    <p v-if="err" class="note err" role="alert">{{ err }}</p>

    <button type="button" class="ddb fmobbtn" :class="{ on: nActive }" :aria-expanded="fopen" aria-controls="fstrip" @click="fopen = !fopen">Filtros{{ nActive ? ` · ${nActive}` : '' }} ▾</button>
    <div id="fstrip" class="fstrip" :class="{ open: fopen }" role="group" aria-label="Filtros">
      <div class="fg"><span class="code muted">Color</span>
        <span class="row colors" role="group" aria-label="Color">
          <button v-for="c in ['W', 'U', 'B', 'R', 'G', 'C']" :key="c" type="button" class="cbtn" :class="[c, { on: state.color.includes(c) }]" :aria-pressed="state.color.includes(c)" :title="COLOR_NAME[c]" :aria-label="COLOR_NAME[c]" @click="setQ({ color: toggle(state.color, c).join('') })" />
        </span>
      </div>
      <div class="fg"><span class="code muted">Tipo</span>
        <span class="row" role="group" aria-label="Tipo">
          <button v-for="t in typeOpts" :key="t.k" type="button" class="rbtn" :class="{ on: state.type.includes(t.k) }" :aria-pressed="state.type.includes(t.k)" @click="setQ({ tipo: toggle(state.type, t.k).join(',') })">{{ TYPE_LABEL[t.k] }} <b>{{ t.n }}</b></button>
        </span>
      </div>
      <label class="fg code muted">Mazo
        <select class="sel" :value="state.deck ?? ''" aria-label="Filtrar por mazo" @change="setQ({ mazo: ($event.target as HTMLSelectElement).value })">
          <option value="">Todos</option>
          <option v-for="[id, n] in deckOpts" :key="id" :value="id">{{ n }}</option>
        </select>
      </label>
      <input class="sinp" type="search" :value="state.q" placeholder="Buscar en la lista" aria-label="Buscar en la lista" @input="setQ({ q: ($event.target as HTMLInputElement).value })">
      <span class="fcount"><span class="code muted">{{ nActive || state.estado ? `${shown.length} de ${totalCount} cartas` : '' }}</span>
        <button v-if="nActive" type="button" class="rbtn" @click="setQ({ color: '', tipo: '', mazo: '', q: '' })">Limpiar · {{ nActive }}</button></span>
    </div>

    <p v-if="!items.length" class="muted small">La lista está vacía. Las sugerencias marcadas para comprar llegan aquí.</p>
    <p v-else-if="!shown.length" class="note">Ninguna carta de la lista cumple estos filtros.</p>
    <section v-for="g in groups" :key="g.key" class="grp">
      <div v-if="state.orden === 'mazo'" class="gh">
        <NuxtLink v-if="g.deckId" :to="`/mazos/${g.deckId}`" class="gt">{{ g.title }}</NuxtLink><b v-else class="gt">{{ g.title }}</b>
        <span v-if="g.deckId && missing.has(g.deckId)" class="chip warn">Faltan {{ missing.get(g.deckId) }} para 100</span>
        <span class="code gf">{{ g.falta ? `Falta ${fmtClp(g.falta)}` : 'Sin pendientes' }}</span>
      </div>
      <div v-for="i in g.rows" :key="i.name" class="srow" :class="{ done: i.status === 'llego' }">
        <button type="button" class="gopen th" :aria-label="`Ver ${i.name} en grande`" @click="openCard(flat, flatIdx.get(i.name)!)"><img v-if="i.oracleId" :src="`/img/small/${i.oracleId}`" alt="" width="44" height="62" loading="lazy"><span v-else class="ph" /></button>
        <div class="nm"><button type="button" class="nameb" :aria-label="`Ver ${i.name} en grande`" @click="openCard(flat, flatIdx.get(i.name)!)"><b>{{ i.name }}</b></button><span v-if="i.source === 'scryfall'" class="small muted"> · precio de respaldo</span>
          <div v-if="state.orden === 'precio' && i.deck" class="small muted">{{ short(i.deck) }}</div></div>
        <div class="pr"><b class="num">{{ fmtClp(i.clp) }}</b><span class="pbar"><i :style="{ width: Math.round(((i.clp ?? 0) / maxClp) * 100) + '%' }" /></span></div>
        <span class="chg num hide-sm" :style="{ color: i.change >= 10 ? 'var(--wn)' : i.change <= -10 ? 'var(--gd)' : 'var(--mu)' }">{{ !i.change ? '·' : (i.change > 0 ? '+' : '') + i.change + '%' }}</span>
        <div class="st">
          <span class="steps" role="group" :aria-label="`Estado de ${i.name}`">
            <button v-for="([k, l], n) in STATES" :key="k" type="button" class="sb" :disabled="!me?.admin" :aria-pressed="i.status === k" :aria-label="`Marcar ${i.name} como ${l}`" @click="setStatus(i.name, k)"><span class="sq" :style="n <= stepIdx(i.status) ? { background: STATE_COLOR[i.status], borderColor: STATE_COLOR[i.status] } : {}" /></button>
          </span>
          <span class="code sl" :style="{ color: STATE_COLOR[i.status] }">{{ STATES[stepIdx(i.status)]?.[1] }}</span>
          <span v-if="i.statusAt && i.status !== 'pendiente'" class="small muted gsub">{{ fmtDate(i.statusAt) }}</span>
        </div>
        <button v-if="me?.admin" type="button" class="x" :aria-label="`Quitar ${i.name} de la lista`" @click="remove(i.name)"><svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true"><path d="M2 2 12 12M12 2 2 12" stroke="currentColor" stroke-width="1.6" fill="none" /></svg></button>
      </div>
    </section>
    <section id="nuevas" class="card">
      <h2>Cartas nuevas para los comandantes</h2>
      <p class="small muted">Lista «New Cards» de EDHREC para cada comandante y para las estrategias elegidas, sin las que ya están en ese mazo. Se actualiza cada día.</p>
      <p v-if="!news.newCards.length" class="small muted">Nada nuevo por ahora.</p>
      <div v-else class="scroll"><table>
        <thead><tr><th /><th>Carta</th><th>Mazo</th><th class="hide-sm">Estrategia</th><th class="r">Se juega</th><th class="r">Precio</th><th /></tr></thead>
        <tbody>
          <tr v-for="(c, n) in news.newCards" :key="c.deckId + c.name">
            <td style="width: 44px"><button type="button" class="gopen" :aria-label="`Ver ${c.name} en grande`" @click="openCard(news.newCards, n)"><img v-if="c.oracleId" :src="`/img/small/${c.oracleId}`" alt="" width="36" height="50" loading="lazy" style="display: block; width: 36px; height: 50px; object-fit: cover; border-radius: 2px"></button></td>
            <td><button type="button" class="nameb" :aria-label="`Ver ${c.name} en grande`" @click="openCard(news.newCards, n)"><b>{{ c.name }}</b></button></td>
            <td class="code"><NuxtLink :to="`/mazos/${c.deckId}`" style="color: var(--ink)">{{ c.deck }}</NuxtLink></td>
            <td class="small muted hide-sm">{{ c.theme ?? 'general' }}</td>
            <td class="r num">{{ fmtPct(c.inclusion) }}</td>
            <td class="r num">{{ fmtClp(c.clp) }}</td>
            <td class="r" style="white-space: nowrap">
              <button v-if="!inList.has(c.name)" type="button" class="btn link code" @click="addNew(c.name, c.deckId)">+ Compras</button>
              <span v-else class="code muted">En lista</span>
              <button type="button" class="btn link code" style="color: var(--mu); margin-left: 10px" title="No me gusta" @click="dislikeNew(c.name)">✕</button>
            </td>
          </tr>
        </tbody>
      </table></div>
    </section>
    <CardByName v-model:index="modalIdx" :list="modalList" />
  </main>
</template>

<style scoped>
.head { display: flex; align-items: flex-end; justify-content: space-between; gap: 24px; flex-wrap: wrap; }
.head h1 { margin: 0; }
.pend { display: flex; flex-direction: column; align-items: flex-end; gap: 6px; }
.pend b { font: 700 clamp(34px, 5vw, 60px)/1 var(--code); letter-spacing: -.02em; }
.seg { display: flex; height: 8px; margin-top: 26px; background: var(--ln); }
.seg .s-pendiente { background: var(--ink); } .seg .s-comprada { background: var(--ac); }
.seg .s-en_camino { background: repeating-linear-gradient(45deg, var(--ac) 0 3px, var(--bg) 3px 6px); } .seg .s-llego { background: var(--gd); }
.stabs { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 24px; }
.stabs button { all: unset; cursor: pointer; display: flex; flex-direction: column; gap: 4px; padding: 12px 0; min-height: 44px; border-bottom: 3px solid transparent; box-sizing: border-box; }
.stabs button.on { border-bottom-color: var(--ink); }
.stabs button:focus-visible { outline: 2px solid var(--ac); }
.stabs b { font: 700 clamp(22px, 3vw, 34px)/1 var(--code); }
.tbar { margin-top: 18px; gap: 16px; flex-wrap: wrap; }
.osw { display: flex; }
.osw button { font: 700 12px/1 var(--code); text-transform: uppercase; letter-spacing: .05em; padding: 0 14px; min-height: 44px; border: 1px solid var(--ink); background: transparent; color: var(--ink); cursor: pointer; }
.osw button + button { margin-left: -1px; }
.osw button.on { background: var(--ink); color: var(--bg); }
.addf { flex-wrap: nowrap; }
.add { flex: 1 1 240px; min-height: 44px; padding: 0 12px; border: 1px solid var(--ink); background: var(--sf); }
.fstrip { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 28px; margin-top: 18px; padding: 10px 0; border-top: 1px solid var(--ink); border-bottom: 1px solid var(--ln); }
.fg { display: flex; align-items: center; gap: 8px; }
.colors { gap: 8px; }
.cbtn { width: 28px; height: 28px; border: 1px solid var(--ink); cursor: pointer; padding: 0; }
.cbtn.W { background: #D9A400 } .cbtn.U { background: #1F3BFF } .cbtn.B { background: #6A2FD6 } .cbtn.R { background: #FF4A1C } .cbtn.G { background: #2FA52A } .cbtn.C { background: #B9B9B2 }
.cbtn.on { outline: 2px solid var(--ink); outline-offset: 2px; }
.rbtn { flex: none; white-space: nowrap; font: 700 12px/1 var(--code); text-transform: uppercase; letter-spacing: .05em; border: 1px solid var(--ink); background: transparent; color: var(--ink); padding: 0 12px; min-height: 40px; cursor: pointer; }
.rbtn.on { background: var(--ink); color: var(--bg); }
.sel { min-height: 40px; border: 1px solid var(--ink); background: var(--sf); padding: 0 10px; font: 14px var(--font); color: var(--ink); }
.sinp { min-height: 40px; width: 210px; border: 1px solid var(--ink); background: var(--sf); padding: 0 12px; font: 15px var(--font); color: var(--ink); }
.fcount { margin-left: auto; display: flex; align-items: center; gap: 14px; }
.ddb { font: 700 12px/1 var(--code); text-transform: uppercase; letter-spacing: .05em; border: 1px solid var(--ink); background: transparent; color: var(--ink); padding: 10px 12px; cursor: pointer; min-height: 44px; white-space: nowrap; }
.ddb.on { background: var(--ink); color: var(--bg); }
.fmobbtn { display: none; margin-top: 16px; }
.grp { margin-top: 22px; }
.gh { display: flex; align-items: center; gap: 14px; padding: 14px 0 12px; border-top: 2px solid var(--ink); flex-wrap: wrap; }
.gt { font-family: var(--display, inherit); font-weight: 850; font-stretch: 122%; text-transform: uppercase; font-size: 22px; line-height: .95; color: var(--ink); text-decoration: none; }
.gf { margin-left: auto; }
.srow { display: grid; grid-template-columns: 52px minmax(0, 1fr) 200px 70px 190px 44px; grid-template-areas: "th nm pr chg st x"; gap: 16px; align-items: center; padding: 8px 0; border-top: 1px solid var(--ln); }
.srow.done .nm, .srow.done .th, .srow.done .pr { opacity: .6; }
.th { grid-area: th; } .nm { grid-area: nm; min-width: 0; } .pr { grid-area: pr; text-align: right; } .chg { grid-area: chg; text-align: right; } .st { grid-area: st; } .x { grid-area: x; }
.th img, .ph { display: block; width: 44px; height: 62px; border: 1px solid var(--ink); border-radius: 3px; background: var(--ln); object-fit: cover; }
.pr b { font-size: 16px; }
.pbar { display: block; height: 4px; background: var(--ln); margin-top: 6px; }
.pbar i { display: block; height: 4px; background: var(--ink); }
.steps { display: flex; width: 120px; background: linear-gradient(var(--ink), var(--ink)) 15px 50% / 90px 1px no-repeat; }
.sb { all: unset; box-sizing: border-box; cursor: pointer; width: 30px; height: 32px; display: flex; align-items: center; justify-content: center; }
.sb:disabled { cursor: default; }
.sb:focus-visible { outline: 2px solid var(--ac); }
.sq { display: block; width: 14px; height: 14px; border: 1px solid var(--ink); background: var(--bg); }
.sl { display: block; margin-top: 2px; }
.gsub { display: block; margin-top: 3px; }
.x { all: unset; box-sizing: border-box; cursor: pointer; width: 44px; height: 44px; display: flex; align-items: center; justify-content: center; color: var(--mu); }
.x:focus-visible { outline: 2px solid var(--ac); }
.nameb { all: unset; cursor: zoom-in; text-decoration: underline dotted; text-underline-offset: 3px; }
.gopen { all: unset; cursor: zoom-in; display: block; }
.nameb:focus-visible, .gopen:focus-visible { outline: 2px solid var(--ac); }
.r { text-align: right; }
@media (max-width: 600px) {
  .stabs { grid-template-columns: none; grid-auto-flow: column; grid-auto-columns: max-content; overflow-x: auto; gap: 20px; }
  .tbar .addf { width: 100%; }
  .fmobbtn { display: inline-flex; align-items: center; }
  .fstrip { display: none; flex-direction: column; align-items: stretch; gap: 14px; }
  .fstrip.open { display: flex; }
  .fg { flex-wrap: wrap; } .sinp { width: 100%; } .fcount { margin-left: 0; }
  .srow { grid-template-columns: 44px minmax(0, 1fr) auto; grid-template-areas: "th nm pr" "st st x"; gap: 6px 12px; padding: 10px 0; }
  .st { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; } .sl { margin-top: 0; } .gsub { margin-top: 0; }
  .gf { margin-left: 0; }
}
</style>
