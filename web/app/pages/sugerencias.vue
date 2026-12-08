<script setup lang="ts">
useHead({ title: 'Sugerencias' })
const status = ref('nueva')
const { data, refresh } = await useApi('/api/suggestions', { query: { status }, watch: [status], default: () => ({ suggestions: [] as any[], counts: {} as Record<string, number>, fx: null, lastRun: null }) })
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
  // Sin sesión de edición, el botón lleva a entrar y luego vuelve aquí
  if (!me.value?.admin) return navigateTo({ path: '/editar', query: { volver: '/sugerencias' } })
  try { const r = await fn(); msg.value = r?.reminder ? `${ok} ${r.reminder}` : ok; await refresh() } catch (e: any) { err.value = e.message }
}
const setCopy = (qty: number | null) => act(() => adminCall('/api/admin/inventory', { method: 'PUT', body: { card: sel.value.card, freeQty: qty } }), 'Respuesta guardada para esta carta.')
const apply = (via: string) => act(() => adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'aplicar', via } }), via === 'comprar' ? 'Agregada a la lista de compras.' : 'Aplicada.')
const discard = () => act(async () => { await adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'descartar', reason: reason.value } }); reason.value = '' }, 'Descartada: no vuelve mientras sus números no cambien.')
const later = () => act(() => adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'posponer', days: 7 } }), 'Pospuesta 7 días.')
const dislike = () => act(() => adminCall('/api/admin/prefs', { method: 'PUT', body: { card: sel.value.card, pref: 'no_me_gusta', reason: reason.value } }), `No me gusta: ${sel.value.card} no vuelve a aparecer en ningún mazo (se deshace en Ajustes).`)
const reopen = () => act(() => adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'reabrir' } }), 'Reabierta.')
const n = (v: number | null | undefined) => fmtNum(v)
const allowedDonors = computed(() => (sel.value?.donors ?? []).filter((d: any) => d.allowed))
const blockedDonors = computed(() => (sel.value?.donors ?? []).filter((d: any) => !d.allowed))
const progress = computed(() => (list.value.length ? ((idx.value + 1) / list.value.length) * 100 : 0))
const segs = computed(() => Math.min(list.value.length, 60))
const segOn = computed(() => Math.round(progress.value / 100 * segs.value))
const pad = (n: number) => String(n).padStart(2, '0')
const ink = (identity: string) => deckColors(identity).accent
function stratText(t: any) {
  const th = (t.themes ?? []).filter((h: any) => h.inclusion >= 10).map((h: any) => `${h.name} ${Math.round(h.inclusion)} %`)
  if (th.length) return th.join(' · ')
  return (t.strategy_tags ?? []).map((x: any) => x.label).join(', ') || '—'
}
</script>

<template>
  <main class="wrap">
    <div class="head">
      <h1>Sugerencias</h1>
      <AnalyzeButton />
      <div v-if="mode === 'una' && list.length" class="progbox">
        <div class="prog" aria-hidden="true"><i v-for="k in segs" :key="k" :class="{ on: k <= segOn }" /></div>
        <div class="between"><span class="code">{{ pad(idx + 1) }} / {{ pad(list.length) }}</span><span class="code muted keys">← → para moverte</span></div>
      </div>
      <div class="seg" role="radiogroup" aria-label="Vista">
        <button type="button" role="radio" :aria-checked="mode === 'una'" :class="{ on: mode === 'una' }" @click="mode = 'una'">Una a la vez</button>
        <button type="button" role="radio" :aria-checked="mode === 'global'" :class="{ on: mode === 'global' }" @click="mode = 'global'">Vista global</button>
      </div>
    </div>
    <div class="row filters">
      <span class="seg">
        <button v-for="[k, l] in FILTERS" :key="k" type="button" :class="{ on: status === k }" @click="status = k; idx = 0">{{ l }} {{ data.counts[k] ?? 0 }}</button>
      </span>
      <select v-model="deckFilter" class="deckf code" aria-label="Filtrar por mazo" @change="idx = 0"><option value="">Todos los mazos</option><option v-for="d in decks" :key="d" :value="d">{{ d }}</option></select>
    </div>
    <p v-if="msg" class="note ok" role="status">{{ msg }}</p>
    <p v-if="err" class="note err" role="alert">{{ err }}</p>
    <p v-if="!list.length" class="note warn">No hay sugerencias en esta lista. El job diario las recalcula cada mañana.</p>

    <!-- Vista global -->
    <div v-else-if="mode === 'global'" class="global">
      <section v-for="g in groups" :key="g.deck" class="card gcol">
        <div class="between"><h2>{{ g.deck.split(',')[0] }}</h2><span class="code" :style="{ color: ink(g.identity) }">{{ g.items.length }}</span></div>
        <table>
          <tbody>
            <tr v-for="{ s, i } in g.items" :key="s.id" class="gitem" tabindex="0" @click="open(i)" @keydown.enter="open(i)">
              <td class="w-art"><img v-if="s.cardInfo?.oracleId" :src="`/img/art_crop/${s.cardInfo.oracleId}`" alt="" class="art" loading="lazy"><span v-else class="art" /></td>
              <td><b>{{ s.card }}</b><span class="small muted gsub">{{ s.out ? `sale ${s.out.name}` : 'llena un hueco' }}</span></td>
              <td class="num r" style="color: var(--ac)">{{ fmtNum(s.gain, true) }}</td>
            </tr>
          </tbody>
        </table>
      </section>
    </div>

    <!-- Una a la vez -->
    <div v-else-if="sel" class="stage">
      <div class="pic-col">
        <div class="pic" :style="{ backgroundImage: sel.cardInfo?.oracleId ? `url(/img/large/${sel.cardInfo.oracleId})` : deckColors(sel.deck_identity ?? '').art }" role="img" :aria-label="sel.card" />
        <p class="code muted">SUG-{{ String(sel.id).padStart(4, '0') }}</p>
      </div>

      <div class="info">
        <p class="code" :style="{ color: ink(sel.deck_identity ?? '') }">Entra en {{ sel.deck.split(',')[0] }} · {{ sel.role_label }}<template v-if="sel.in.deficit.role"> · tienes {{ sel.in.deficit.have }}/{{ sel.in.deficit.avg }}</template></p>
        <h2 class="ptitle">{{ sel.card }}</h2>
        <p class="outline">Sale <b>{{ sel.out?.name ?? 'nada' }}</b>{{ sel.out ? ', que queda como copia libre.' : ` (llena un hueco: ${sel.deck_total}/100).` }}</p>
        <div v-if="sel.explain" class="why">
          <p v-if="sel.explain.in.length"><b>Entra porque</b> {{ sel.explain.in.join(' · ') }}.</p>
          <p v-if="sel.explain.out.length"><b>Sale {{ sel.out?.name }} porque</b> {{ sel.explain.out.join(' · ') }}.</p>
          <p v-if="sel.explain.balance.length"><b>Funciones de {{ sel.deck.split(',')[0] }}:</b> {{ sel.explain.balance.join(' · ') }}</p>
        </div>
        <div class="gainrow"><span class="h gain">{{ fmtNum(sel.gain, true) }}</span><span class="code muted">Ganancia en {{ sel.deck.split(',')[0] }}</span></div>
        <div class="scroll"><table>
          <thead><tr><th>Por qué</th><th class="r">{{ sel.card }}</th><th v-if="sel.out" class="r">{{ sel.out.name }}</th><th>Fuente</th></tr></thead>
          <tbody>
            <tr><td>Inclusión en mazos del comandante</td><td class="r num">{{ fmtPct(sel.in.inclusion) }}</td><td v-if="sel.out" class="r num">{{ fmtPct(sel.out.terms.inclusion) }}</td><td><span class="chip">EDHREC</span></td></tr>
            <tr v-for="t in sel.themes ?? []" :key="t.theme"><td>Inclusión en mazos <b>{{ t.name }}</b> (tu estrategia)</td><td class="r num">{{ t.inclusion == null ? '—' : fmtPct(t.inclusion) }}</td><td v-if="sel.out" class="r num">{{ t.out_inclusion == null ? '—' : fmtPct(t.out_inclusion) }}</td><td><span class="chip">EDHREC</span></td></tr>
            <tr><td>Sinergia</td><td class="r"><SynergyChip :value="sel.in.synergy" show-number /></td><td v-if="sel.out" class="r"><SynergyChip :value="sel.out.terms.synergy" show-number /></td><td><span class="chip">EDHREC</span></td></tr>
            <template v-if="sel.in.core != null">
              <tr><td>Sirve a tu estrategia</td><td class="r small">{{ stratText(sel.in) }}</td><td v-if="sel.out" class="r small">{{ stratText(sel.out.terms) }}</td><td><span class="chip">EDHREC · texto</span></td></tr>
              <tr><td>Activa al comandante</td><td class="r small">{{ sel.in.commander_tags.map((t: any) => t.label).join(', ') || '—' }}</td><td v-if="sel.out" class="r small">{{ sel.out.terms.commander_tags.map((t: any) => t.label).join(', ') || '—' }}</td><td><span class="chip">Texto</span></td></tr>
              <tr><td>Balance de funciones</td><td :colspan="sel.out ? 2 : 1" class="r num">{{ fmtNum(sel.balance.value, true) }}</td><td><span class="chip">Rangos</span></td></tr>
              <tr><td><b>Valor</b></td><td class="r num"><b>{{ n(sel.in.core) }}</b></td><td v-if="sel.out" class="r num"><b>{{ n(sel.out.terms.core) }}</b></td><td><span class="chip">Motor</span></td></tr>
            </template>
            <template v-else>
              <tr><td>Déficit de función</td><td class="r num">{{ n(sel.in.deficit.value) }}</td><td v-if="sel.out" class="r num">{{ n(sel.out.terms.deficit.value) }}</td><td><span class="chip">Scryfall</span></td></tr>
              <tr><td><b>Encaje</b></td><td class="r num"><b>{{ n(sel.in.fit) }}</b></td><td v-if="sel.out" class="r num"><b>{{ n(sel.out.terms.fit) }}</b></td><td><span class="chip">Motor</span></td></tr>
            </template>
          </tbody>
        </table></div>
        <p v-if="sel.in.core != null" class="small muted">Valor = {{ sel.weights.inclusion }} × inclusión + {{ sel.weights.synergy }} × sinergia + {{ sel.weights.strategy }} × estrategia + {{ sel.weights.commander }} si activa al comandante. Sin dato en EDHREC cuenta como {{ sel.weights.neutral }} %, no 0. Ganancia = {{ sel.calc }} · muestra {{ sel.sample.num_decks }} mazos{{ sel.sample.small ? ' (pequeña)' : '' }}</p>
        <p v-else class="small muted">Encaje = {{ sel.weights.inclusion }} × inclusión + {{ sel.weights.synergy }} × sinergia + {{ sel.weights.deficit }} × déficit · {{ sel.calc }} · muestra {{ sel.sample.num_decks }} mazos{{ sel.sample.small ? ' (pequeña)' : '' }}</p>
        <div v-if="sel.alternatives?.length" class="alts">
          <p class="code muted">Otras que podrían salir</p>
          <p v-for="a in sel.alternatives" :key="a.name" class="small"><b>{{ a.name }}</b> <span class="num muted">{{ fmtNum(a.gain, true) }}</span> · {{ a.why.join(' · ') || 'menor ganancia' }}</p>
        </div>
        <div v-if="sel.history.length || sel.notes.length" class="journal">
          <p class="code muted">Tu bitácora e historial · no cambia el puntaje</p>
          <p v-for="j in sel.notes" :key="j.id" class="small">«{{ j.body }}» · {{ j.deck }}</p>
          <p v-for="h in sel.history" :key="h.created_at + h.card_name + h.deck" class="small">{{ h.direction === 'in' ? 'Entró' : 'Salió' }} {{ h.card_name }} · {{ h.deck }} · {{ h.reason || 'sin motivo' }} · {{ fmtDate(h.created_at) }}</p>
        </div>
      </div>

      <div class="side">
        <p class="code muted">¿De dónde la sacas?</p>
        <div v-if="sel.source.status === 'preguntar'" class="ask">
          <span>¿Tienes otra copia libre de <b>{{ sel.card }}</b>? Se recuerda.</span>
          <span class="row"><button class="btn soft" type="button" @click="setCopy(1)">Sí, tengo</button><button class="btn" type="button" @click="setCopy(0)">No tengo</button></span>
        </div>
        <div v-else-if="sel.source.status === 'copia_libre'" class="opts">
          <button type="button" class="opt" @click="apply('copia')"><b>Tengo otra copia</b><span class="small muted">nadie pierde nada · aplicar</span></button>
          <button class="btn link" type="button" @click="setCopy(null)">Cambiar respuesta</button>
        </div>
        <div v-else class="opts">
          <button type="button" class="opt" @click="apply('comprar')"><b>Comprar <span class="num">{{ fmtClp(sel.buyClp) }}</span></b><span class="small muted">Card Kingdom · nadie pierde nada</span></button>
          <button v-for="d in allowedDonors" :key="d.deck_id" type="button" class="opt" @click="apply('mover')"><b>Mover desde {{ d.deck.split(',')[0] }} <span class="num" :style="{ color: d.net > 0 ? 'var(--gd)' : 'var(--rd)' }">{{ fmtNum(d.net, true) }}</span></b><span class="small muted">ganancia neta de los dos mazos · gratis</span><span v-if="d.balance_text?.length" class="small muted">{{ d.deck.split(',')[0] }}: {{ d.balance_text.join(' · ') }}</span></button>
        </div>
        <p v-for="d in blockedDonors" :key="'b' + d.deck_id" class="small muted">No se ofrece mover desde {{ d.deck.split(',')[0] }}: {{ d.blocked ?? `es Principal y ${sel.deck} es Secundario` }}.</p>

        <div v-if="sel.status === 'nueva' || sel.status === 'pospuesta'" class="actions">
          <input v-model="reason" class="reason" placeholder="Motivo para descartar (opcional)" aria-label="Motivo para descartar">
          <div class="two"><button class="btn" type="button" @click="later">Posponer 7d</button><button class="btn" type="button" @click="discard">Descartar</button></div>
          <button class="btn" type="button" title="No volver a sugerir esta carta en ningún mazo" @click="dislike">No me gusta esta carta</button>
        </div>
        <div v-else class="actions"><span class="small muted">Estado: {{ sel.status }}{{ sel.statusReason ? ` · ${sel.statusReason}` : '' }}</span><button class="btn" type="button" @click="reopen">Reabrir</button></div>
        <p v-if="!me?.admin" class="small muted">Al tocar un botón te pide tu clave de edición una vez y vuelves aquí.</p>

        <div class="between navrow">
          <button type="button" class="code navb" :disabled="idx === 0" @click="go(-1)">← Anterior</button>
          <button type="button" class="code navb nx" :disabled="idx >= list.length - 1" @click="go(1)">Siguiente →</button>
        </div>
        <template v-if="queue.length">
          <p class="code muted" style="margin-top: 8px">Siguen</p>
          <table class="queue">
            <tbody>
              <tr v-for="(q, k) in queue.slice(0, 4)" :key="q.id" tabindex="0" @click="go(k + 1)" @keydown.enter="go(k + 1)">
                <td class="code muted">{{ pad(idx + k + 2) }}</td><td><b>{{ q.card }}</b></td>
                <td class="code" :style="{ color: ink(q.deck_identity ?? '') }">→ {{ q.deck.split(',')[0] }}</td>
                <td class="num r" style="color: var(--ac)">{{ fmtNum(q.gain, true) }}</td>
              </tr>
            </tbody>
          </table>
        </template>
      </div>
    </div>
  </main>
</template>

<style scoped>
.head { display: flex; align-items: flex-end; gap: 16px 30px; flex-wrap: wrap; }
.progbox { flex: 1 1 260px; padding-bottom: 4px; display: flex; flex-direction: column; gap: 6px; }
.prog { display: flex; gap: 2px; }
.prog i { flex: 1; height: 6px; background: var(--ln); }
.prog i.on { background: var(--ink); }
.filters { border-top: 1px solid var(--ink); padding-top: 10px; justify-content: space-between; }
.filters .seg { flex-wrap: wrap; }
.deckf { min-height: 36px; border: 1px solid var(--ink); padding: 0 10px; background: var(--sf); }
.stage { display: grid; grid-template-columns: minmax(220px, 310px) minmax(0, 1fr) minmax(260px, 320px); gap: 36px; align-items: start; }
.pic-col { display: flex; flex-direction: column; gap: 8px; position: sticky; top: 80px; }
.pic { aspect-ratio: 146 / 204; background-size: cover; background-position: center top; border-radius: 10px; }
.info { display: flex; flex-direction: column; gap: 12px; }
/* El tamaño sigue el ancho de la columna central: nombres largos (Heroic Intervention) no se montan sobre la derecha */
.stage > :nth-child(2) { container-type: inline-size; min-width: 0; }
.ptitle { font-size: clamp(28px, 7.5cqi, 58px); overflow-wrap: anywhere; }
.outline { font-size: 16px; }
.gainrow { display: flex; align-items: baseline; gap: 14px; border-top: 1px solid var(--ink); padding-top: 10px; flex-wrap: wrap; }
.gain { font-size: clamp(44px, 5vw, 64px); color: var(--ac); }
.journal { border-left: 3px solid var(--ink); padding: 2px 0 2px 12px; display: flex; flex-direction: column; gap: 4px; }
.side { display: flex; flex-direction: column; gap: 10px; }
.opts { display: flex; flex-direction: column; border-top: 1px solid var(--ink); }
.opt { padding: 12px 0; border: 0; border-bottom: 1px solid var(--ln); background: none; display: flex; flex-direction: column; gap: 2px; text-align: left; cursor: pointer; }
.opt:hover:not(:disabled) b { color: var(--ac); }
.opt:disabled { cursor: not-allowed; }
.ask { border-top: 1px solid var(--ink); border-left: 3px solid var(--ac); padding: 10px 0 10px 12px; display: flex; flex-direction: column; gap: 10px; }
.actions { display: flex; flex-direction: column; gap: 10px; margin-top: 8px; }
.two { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.two .btn { padding: 0 10px; white-space: nowrap; }
.reason { min-height: 44px; padding: 0 12px; border: 1px solid var(--ink); background: var(--sf); }
.navrow { margin-top: 10px; }
.navb { background: none; border: 0; padding: 6px 0; cursor: pointer; text-decoration: underline; text-underline-offset: 3px; color: var(--ink); }
.navb.nx { color: var(--ac); }
.navb:disabled { opacity: .35; cursor: default; }
.queue tr, .gitem { cursor: pointer; }
.queue tr:hover b, .gitem:hover b { color: var(--ac); }
.global { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 360px), 1fr)); gap: 24px 36px; align-items: start; }
.w-art { width: 56px; }
.art { width: 48px; height: 32px; object-fit: cover; background: var(--ln); display: block; }
.gsub { display: block; }
.r { text-align: right; }
@media (max-width: 1100px) {
  .stage { grid-template-columns: minmax(200px, 260px) minmax(0, 1fr); }
  .side { grid-column: 1 / -1; }
}
@media (max-width: 700px) {
  .stage { grid-template-columns: 1fr; gap: 20px; }
  .pic-col { position: static; }
  .pic { aspect-ratio: 16 / 10; background-position: center 20%; }
  .keys { display: none; }
}
.why { border-left: 3px solid var(--ac); padding: 4px 0 4px 12px; display: flex; flex-direction: column; gap: 4px; }
.why p { margin: 0; }
.alts { display: flex; flex-direction: column; gap: 2px; }
.alts p { margin: 0; }
</style>
