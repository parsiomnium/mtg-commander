<script setup lang="ts">
useHead({ title: 'Sugerencias' })
const status = ref('nueva')
const { data, refresh } = await useFetch('/api/suggestions', { query: { status }, watch: [status], default: () => ({ suggestions: [] as any[], counts: {} as Record<string, number>, fx: null, lastRun: null }) })
const { data: me } = useMe()
const mode = useCookie<'una' | 'global'>('vista_sugerencias', { default: () => 'una' })
const deckFilter = ref('')
const decks = computed(() => [...new Set(data.value.suggestions.map((s: any) => s.deck))])
const list = computed(() => data.value.suggestions.filter((s: any) => !deckFilter.value || s.deck === deckFilter.value))
const idx = ref(0)
watch([list, deckFilter, status], () => { if (idx.value >= list.value.length) idx.value = Math.max(0, list.value.length - 1) })
const sel = computed(() => list.value[idx.value] ?? null)
const queue = computed(() => list.value.slice(idx.value + 1, idx.value + 7))
const groups = computed(() => {
  const g = new Map<string, { deck: string, identity: string, items: { s: any, i: number }[] }>()
  list.value.forEach((s: any, i: number) => {
    if (!g.has(s.deck)) g.set(s.deck, { deck: s.deck, identity: s.deck_identity ?? '', items: [] })
    g.get(s.deck)!.items.push({ s, i })
  })
  return [...g.values()]
})
const go = (d: number) => { idx.value = Math.min(Math.max(0, idx.value + d), Math.max(0, list.value.length - 1)); msg.value = ''; err.value = '' }
const open = (i: number) => { idx.value = i; mode.value = 'una'; msg.value = ''; err.value = '' }
function onKey(e: KeyboardEvent) {
  if (mode.value !== 'una' || (e.target as HTMLElement)?.closest?.('input, textarea, select')) return
  if (e.key === 'ArrowRight') go(1)
  if (e.key === 'ArrowLeft') go(-1)
}
onMounted(() => window.addEventListener('keydown', onKey))
onBeforeUnmount(() => window.removeEventListener('keydown', onKey))

const msg = ref(''), err = ref(''), reason = ref('')
const FILTERS = [['nueva', 'Nuevas'], ['pospuesta', 'Pospuestas'], ['descartada', 'Descartadas'], ['aplicada', 'Aplicadas']]
async function act(fn: () => Promise<any>, ok: string) {
  msg.value = ''; err.value = ''
  try { const r = await fn(); msg.value = r?.reminder ? `${ok} ${r.reminder}` : ok; await refresh() } catch (e: any) { err.value = e.message }
}
const setCopy = (qty: number | null) => act(() => adminCall('/api/admin/inventory', { method: 'PUT', body: { card: sel.value.card, freeQty: qty } }), 'Respuesta guardada para esta carta.')
const apply = (via: string) => act(() => adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'aplicar', via } }), via === 'comprar' ? 'Agregada a la lista de compras.' : 'Aplicada.')
const discard = () => act(async () => { await adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'descartar', reason: reason.value } }); reason.value = '' }, 'Descartada: no vuelve mientras sus números no cambien.')
const later = () => act(() => adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'posponer', days: 7 } }), 'Pospuesta 7 días.')
const reopen = () => act(() => adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'reabrir' } }), 'Reabierta.')
const n = (v: number | null | undefined) => fmtNum(v)
const allowedDonors = computed(() => (sel.value?.donors ?? []).filter((d: any) => d.allowed))
const blockedDonors = computed(() => (sel.value?.donors ?? []).filter((d: any) => !d.allowed))
const progress = computed(() => (list.value.length ? ((idx.value + 1) / list.value.length) * 100 : 0))
</script>

<template>
  <main class="wrap">
    <div class="head">
      <h1>Sugerencias</h1>
      <div v-if="mode === 'una' && list.length" class="prog"><i :style="{ width: progress + '%' }" /></div>
      <b v-if="mode === 'una' && list.length" class="num">{{ idx + 1 }} de {{ list.length }}</b>
      <div class="seg" role="radiogroup" aria-label="Vista">
        <button type="button" role="radio" :aria-checked="mode === 'una'" :class="{ on: mode === 'una' }" @click="mode = 'una'"><Icon name="tarjeta" /> Una a la vez</button>
        <button type="button" role="radio" :aria-checked="mode === 'global'" :class="{ on: mode === 'global' }" @click="mode = 'global'"><Icon name="lista" /> Vista global</button>
      </div>
    </div>
    <div class="row">
      <button v-for="[k, l] in FILTERS" :key="k" type="button" class="chipbtn" :class="{ on: status === k }" @click="status = k; idx = 0">{{ l }} ({{ data.counts[k] ?? 0 }})</button>
      <select v-model="deckFilter" class="deckf" aria-label="Filtrar por mazo" @change="idx = 0"><option value="">Todos los mazos</option><option v-for="d in decks" :key="d" :value="d">{{ d }}</option></select>
    </div>
    <p v-if="msg" class="note ok" role="status">{{ msg }}</p>
    <p v-if="err" class="note err" role="alert">{{ err }}</p>
    <p v-if="!list.length" class="note warn">No hay sugerencias en esta lista. El job diario las recalcula cada mañana.</p>

    <!-- Vista global -->
    <div v-else-if="mode === 'global'" class="global">
      <section v-for="g in groups" :key="g.deck" class="card gcol">
        <h2 class="row" style="gap: 8px"><span class="dot" :style="{ background: deckColors(g.identity).accent }" />{{ g.deck }} <span class="small muted">{{ g.items.length }}</span></h2>
        <button v-for="{ s, i } in g.items" :key="s.id" type="button" class="gitem" @click="open(i)">
          <img v-if="s.cardInfo?.oracleId" :src="`/img/art_crop/${s.cardInfo.oracleId}`" alt="" class="art" loading="lazy">
          <span class="art" v-else />
          <span class="gtext"><b>{{ s.card }}</b><span class="small muted">{{ s.out ? `sale ${s.out.name}` : 'llena un hueco' }}</span></span>
          <b class="gain num">{{ fmtNum(s.gain, true) }}</b>
        </button>
      </section>
    </div>

    <!-- Una a la vez -->
    <div v-else-if="sel" class="stage">
      <button type="button" class="nav" aria-label="Anterior" :disabled="idx === 0" @click="go(-1)"><Icon name="prev" :size="26" /></button>
      <article class="focus">
        <div class="pic" :style="{ backgroundImage: sel.cardInfo?.oracleId ? `url(/img/normal/${sel.cardInfo.oracleId})` : 'linear-gradient(165deg, #3FA36C, #17171C)' }">
          <div class="pic-info">
            <span class="tagw">{{ sel.role_label }}{{ sel.in.deficit.role ? ` · tienes ${sel.in.deficit.have} de ${sel.in.deficit.avg}` : '' }}</span>
            <h2 class="ptitle">{{ sel.card }}</h2>
            <p class="small">para {{ sel.deck }}</p>
          </div>
        </div>
        <div class="fbody">
          <div class="pair">
            <div class="gbox"><span class="small">Ganancia</span><b>{{ fmtNum(sel.gain, true) }}</b></div>
            <div class="obox"><span class="small">Sale</span><b>{{ sel.out?.name ?? 'Nada' }}</b><span class="small muted">{{ sel.out ? 'queda como copia libre' : `llena un hueco (${sel.deck_total}/100)` }}</span></div>
          </div>

          <div class="stack" style="gap: 8px">
            <b>¿De dónde la sacas?</b>
            <div v-if="sel.source.status === 'preguntar'" class="ask">
              <span>¿Tienes otra copia libre de <b>{{ sel.card }}</b>? Se recuerda.</span>
              <span class="row"><button class="btn soft" type="button" :disabled="!me?.admin" @click="setCopy(1)">Sí, tengo</button><button class="btn" type="button" :disabled="!me?.admin" @click="setCopy(0)">No tengo</button></span>
            </div>
            <div v-else-if="sel.source.status === 'copia_libre'" class="note ok row">
              <span>Usa tu copia libre: nadie pierde nada.</span>
              <button class="btn primary" type="button" :disabled="!me?.admin" @click="apply('copia')">Aplicar con la copia</button>
              <button class="btn link" type="button" :disabled="!me?.admin" @click="setCopy(null)">Cambiar respuesta</button>
            </div>
            <div v-else class="opts">
              <button type="button" class="opt" :disabled="!me?.admin" @click="apply('comprar')"><b>Comprar</b><span class="num">{{ fmtClp(sel.buyClp) }}</span><span class="small muted">nadie pierde nada</span></button>
              <button v-for="d in allowedDonors" :key="d.deck_id" type="button" class="opt" :disabled="!me?.admin" @click="apply('mover')"><b>Mover de {{ d.deck.split(',')[0] }}</b><span>Gratis</span><span class="small" :style="{ color: d.net > 0 ? 'var(--gd)' : 'var(--rd)' }">neta {{ fmtNum(d.net, true) }}</span></button>
            </div>
            <p v-for="d in blockedDonors" :key="'b' + d.deck_id" class="small muted">No se ofrece mover desde {{ d.deck }}: es Principal y {{ sel.deck }} es Secundario.</p>
          </div>

          <details class="why">
            <summary>Por qué, con números</summary>
            <div class="scroll"><table>
              <thead><tr><th>Dato</th><th class="r">{{ sel.card }}</th><th v-if="sel.out" class="r">{{ sel.out.name }}</th></tr></thead>
              <tbody>
                <tr><td>Inclusión en EDHREC</td><td class="r num">{{ fmtPct(sel.in.inclusion) }}</td><td v-if="sel.out" class="r num">{{ fmtPct(sel.out.terms.inclusion) }}</td></tr>
                <tr><td>Sinergia</td><td class="r num">{{ fmtNum(sel.in.synergy, true) }}</td><td v-if="sel.out" class="r num">{{ fmtNum(sel.out.terms.synergy, true) }}</td></tr>
                <tr><td>Déficit de función</td><td class="r num">{{ n(sel.in.deficit.value) }}</td><td v-if="sel.out" class="r num">{{ n(sel.out.terms.deficit.value) }}</td></tr>
                <tr><td><b>Encaje</b></td><td class="r num"><b>{{ n(sel.in.fit) }}</b></td><td v-if="sel.out" class="r num"><b>{{ n(sel.out.terms.fit) }}</b></td></tr>
              </tbody>
            </table></div>
            <p class="small muted">Encaje = {{ sel.weights.inclusion }} × inclusión + {{ sel.weights.synergy }} × sinergia + {{ sel.weights.deficit }} × déficit · {{ sel.deck }}: {{ sel.calc }} · muestra {{ sel.sample.num_decks }} mazos{{ sel.sample.small ? ' (pequeña)' : '' }}</p>
          </details>
          <details v-if="sel.history.length || sel.notes.length" class="why">
            <summary>Tu historial con estas cartas ({{ sel.history.length + sel.notes.length }})</summary>
            <p v-for="h in sel.history" :key="h.created_at + h.card_name + h.deck" class="small">{{ h.direction === 'in' ? 'Entró' : 'Salió' }} {{ h.card_name }} · {{ h.deck }} · {{ h.reason || 'sin motivo' }} · {{ fmtDate(h.created_at) }}</p>
            <p v-for="j in sel.notes" :key="j.id" class="small">Nota · {{ j.deck }}: {{ j.body }}</p>
          </details>

          <div v-if="sel.status === 'nueva' || sel.status === 'pospuesta'" class="actions">
            <button class="btn" type="button" :disabled="!me?.admin" @click="later">Posponer 7 días</button>
            <input v-model="reason" class="reason" placeholder="Motivo para descartar (opcional)" aria-label="Motivo para descartar">
            <button class="btn" type="button" :disabled="!me?.admin" @click="discard">Descartar</button>
          </div>
          <div v-else class="actions"><span class="small muted">Estado: {{ sel.status }}{{ sel.statusReason ? ` · ${sel.statusReason}` : '' }}</span><button class="btn" type="button" :disabled="!me?.admin" @click="reopen">Reabrir</button></div>
          <p v-if="!me?.admin" class="small muted">Para responder o aplicar, <NuxtLink to="/editar">entra para editar</NuxtLink>.</p>
        </div>
      </article>
      <button type="button" class="nav next" aria-label="Siguiente" :disabled="idx >= list.length - 1" @click="go(1)"><Icon name="next" :size="26" /></button>
    </div>

    <div v-if="mode === 'una' && queue.length" class="queue">
      <span class="small muted">Siguen:</span>
      <button v-for="(q, k) in queue" :key="q.id" type="button" class="qchip" @click="go(k + 1)"><i class="dot" :style="{ background: deckColors(q.deck_identity ?? '').accent }" />{{ q.card }} → {{ q.deck.split(',')[0] }}</button>
    </div>
  </main>
</template>

<style scoped>
.head { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; }
.prog { flex: 1 1 160px; height: 8px; border-radius: 4px; background: var(--ln); overflow: hidden; }
.prog i { display: block; height: 100%; background: var(--mana-G); }
.seg { display: inline-flex; border: 1px solid var(--ln); border-radius: 12px; overflow: hidden; background: var(--sf); }
.seg button { display: flex; align-items: center; gap: 6px; min-height: 40px; padding: 0 14px; border: 0; background: none; color: var(--mu); cursor: pointer; }
.seg button.on { background: var(--ink); color: #fff; font-weight: 600; }
.chipbtn { min-height: 36px; padding: 0 12px; border-radius: 999px; border: 1px solid var(--ln); background: var(--sf); cursor: pointer; font-size: 14px; }
.chipbtn.on { background: var(--ink); border-color: var(--ink); color: #fff; }
.deckf { min-height: 36px; border-radius: 999px; border: 1px solid var(--ln); padding: 0 12px; background: var(--sf); }
.stage { display: grid; grid-template-columns: 56px minmax(0, 1fr) 56px; gap: 14px; align-items: center; }
.nav { width: 56px; height: 56px; border-radius: 50%; border: 1px solid var(--ln); background: var(--sf); display: grid; place-items: center; cursor: pointer; color: var(--ink); }
.nav.next { background: var(--mana-G); border-color: var(--mana-G); color: #fff; }
.nav:disabled { opacity: .35; cursor: default; }
.focus { background: var(--sf); border-radius: 28px; box-shadow: 0 24px 60px rgba(20, 40, 30, .12); display: grid; grid-template-columns: minmax(240px, 330px) minmax(0, 1fr); overflow: hidden; }
.pic { background-size: cover; background-position: center top; min-height: 460px; position: relative; }
.pic-info { position: absolute; inset: auto 0 0 0; padding: 20px; color: #fff; background: linear-gradient(0deg, rgba(10, 10, 14, .85), rgba(10, 10, 14, 0)); }
.tagw { font-size: 12px; font-weight: 700; padding: 3px 10px; border-radius: 999px; background: #fff; color: var(--gd); }
.ptitle { font-family: var(--display); font-size: 34px; line-height: 1.02; margin-top: 10px; color: #fff; }
.fbody { padding: 24px 26px; display: flex; flex-direction: column; gap: 16px; }
.pair { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
.gbox { padding: 14px; border-radius: 18px; background: var(--gds); }
.gbox b { display: block; font-family: var(--display); font-size: 40px; color: var(--gd); }
.obox { padding: 14px; border-radius: 18px; background: var(--chg); display: flex; flex-direction: column; gap: 4px; }
.ask { padding: 14px; border-radius: 16px; border: 2px dashed var(--mana-U); background: #EEF3FB; display: flex; flex-direction: column; gap: 10px; }
.opts { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; }
.opt { padding: 14px; border-radius: 16px; border: 1px solid var(--ln); background: var(--sf); display: flex; flex-direction: column; gap: 3px; text-align: left; cursor: pointer; }
.opt:hover:not(:disabled) { border-color: var(--ink); }
.why summary { cursor: pointer; font-weight: 600; }
.why { font-size: 14px; }
.actions { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; padding-top: 10px; border-top: 1px solid var(--ln); margin-top: auto; }
.reason { flex: 1 1 180px; min-height: 44px; padding: 0 12px; border-radius: 10px; border: 1px solid var(--ln); background: var(--sf); }
.queue { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.qchip { display: flex; gap: 8px; align-items: center; padding: 7px 12px; border-radius: 999px; background: var(--sf); border: 1px solid var(--ln); font-size: 13px; cursor: pointer; }
.dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; flex: none; }
.global { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr)); gap: 16px; align-items: start; }
.gcol { gap: 6px; }
.gitem { display: grid; grid-template-columns: 44px minmax(0, 1fr) auto; gap: 10px; align-items: center; padding: 8px; border-radius: 12px; border: 0; background: none; text-align: left; cursor: pointer; }
.gitem:hover { background: var(--chg); }
.art { width: 44px; height: 32px; border-radius: 5px; object-fit: cover; background: var(--ln); display: block; }
.gtext { display: flex; flex-direction: column; }
.gain { color: var(--gd); }
.r { text-align: right; }
@media (max-width: 760px) {
  .stage { grid-template-columns: 1fr; }
  .stage .nav { display: none; }
  .focus { grid-template-columns: 1fr; }
  .pic { min-height: 300px; }
}
</style>
