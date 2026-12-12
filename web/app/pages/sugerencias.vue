<script setup lang="ts">
// Sugerencias por mazo: el plan arriba, una línea por cambio y el detalle solo al abrir.
useHead({ title: 'Sugerencias' })
const route = useRoute()
const router = useRouter()
const status = ref('nueva')
const { data, refresh } = await useApi('/api/suggestions', { query: { status }, watch: [status], default: () => ({ suggestions: [] as any[], counts: {} as Record<string, number>, decks: [] as any[], planOptions: {} as any, fx: null, lastRun: null }) })
const { data: me } = useMe()
const short = (d: string) => d.split(',')[0]

// --- Mazo elegido (pestañas: prioridad y proyecto; el resto en «otros») -----------------
const countOf = (id: number) => data.value.suggestions.filter((s: any) => s.deck_id === id).length
const tabDecks = computed(() => data.value.decks.filter((d: any) => d.role === 'prioridad' || d.role === 'proyecto'))
const otherDecks = computed(() => data.value.decks.filter((d: any) => !tabDecks.value.includes(d) && countOf(d.id)))
const deckId = computed<number | null>(() => {
  const q = Number(route.query.mazo)
  if (q && data.value.decks.some((d: any) => d.id === q)) return q
  return (tabDecks.value.find((d: any) => countOf(d.id)) ?? tabDecks.value[0] ?? data.value.decks[0])?.id ?? null
})
const deck = computed<any>(() => data.value.decks.find((d: any) => d.id === deckId.value) ?? null)
const pickDeck = (id: number | string) => { openId.value = null; router.replace({ query: { ...route.query, mazo: String(id) } }) }
const ink = (identity: string) => deckColors(identity).accent

// --- Plan (franja de arriba) -------------------------------------------------------------
const label = (k: string, v: string) => ((data.value.planOptions as any)?.[k === 'protects' ? 'spends' : k] ?? []).find((o: any) => o[0] === v)?.[1] ?? v
const planCells = computed(() => {
  const p = deck.value?.plan
  if (!p) return []
  return [
    ['Gana con', p.wins.map((v: string) => label('wins', v)).join(' · ') || '—'],
    ['Pide', p.wants.map((v: string) => label('wants', v)).join(' · ') || '—'],
    ['Mecánicas', deck.value.mechanics.join(' · ') || '—'],
    ['Usa', p.spends.map((v: string) => label('spends', v)).join(' · ') || '—'],
    ['Cuida', [...p.protects.map((v: string) => label('protects', v)), ...p.protected].join(' · ') || '—'],
  ]
})

// --- Lista del mazo ----------------------------------------------------------------------
const show = ref<'todos' | 'mias' | 'comprar'>('todos')
const mine = (s: any) => s.source?.status === 'copia_libre' || (s.donors ?? []).some((d: any) => d.allowed)
const list = computed(() => data.value.suggestions.filter((s: any) => s.deck_id === deckId.value
  && (show.value === 'todos' || (show.value === 'mias' ? mine(s) : !mine(s)))))
const CONF: Record<string, [string, string]> = { fuerte: ['Fuerte', 'var(--gd)'], buena: ['Buena', 'var(--ac)'], dudosa: ['Dudosa', 'var(--wn)'] }
const conf = (s: any) => CONF[s.conf ?? (s.confidence === 'revisar' ? 'dudosa' : 'buena')] ?? CONF.buena
function srcOf(s: any): [string, string] {
  if (s.source?.status === 'copia_libre') return ['Copia libre', 'var(--gd)']
  const d = (s.donors ?? []).find((x: any) => x.allowed)
  if (d) return [`De ${short(d.deck)}`, 'var(--ac)']
  if (s.source?.status === 'preguntar') return ['¿Hay copia libre?', 'var(--mu)']
  return [`Comprar ${fmtClp(s.buyClp)}`, 'var(--mu)']
}
const reasons = (s: any) => (s.reasons?.length ? s.reasons : (s.explain?.in ?? []).map((t: string) => ({ text: t, ok: true }))).slice(0, 2)

// --- Detalle (una fila abierta a la vez) -----------------------------------------------------
const openId = ref<number | null>(null)
const sel = computed<any>(() => list.value.find((s: any) => s.id === openId.value) ?? null)
function toggleRow(s: any) { openId.value = openId.value === s.id ? null : s.id; msg.value = ''; err.value = ''; showCalc.value = false }
const showCalc = ref(false)

const msg = ref(''), err = ref(''), reason = ref('')
const FILTERS = [['nueva', 'Nuevas'], ['pospuesta', 'Pospuestas'], ['descartada', 'Descartadas'], ['aplicada', 'Aplicadas']]
async function act(fn: () => Promise<any>, ok: string) {
  msg.value = ''; err.value = ''
  if (!me.value?.admin) return navigateTo({ path: '/editar', query: { volver: route.fullPath } })
  try { const r = await fn(); msg.value = r?.reminder ? `${ok} ${r.reminder}` : ok; await refresh() } catch (e: any) { err.value = e.message }
}
const setCopy = (qty: number | null) => act(() => adminCall('/api/admin/inventory', { method: 'PUT', body: { card: sel.value.card, freeQty: qty } }), 'Respuesta guardada para esta carta.')
// De dónde sale la carta: copia libre, otro mazo o compra
const via = ref<'' | 'copia' | 'mover' | 'comprar'>('')
const donorId = ref<number | null>(null)
const outTo = ref<'libre' | 'donante'>('libre')
const donorSel = computed(() => (sel.value?.donors ?? []).find((d: any) => d.deck_id === donorId.value) ?? null)
const allowedDonors = computed(() => (sel.value?.donors ?? []).filter((d: any) => d.allowed))
const blockedDonors = computed(() => (sel.value?.donors ?? []).filter((d: any) => !d.allowed))
function pickVia(v: 'copia' | 'mover' | 'comprar', d: number | null = null) { via.value = v; donorId.value = d; outTo.value = 'libre' }
// Qué sale: la mejor y las alternativas
const outPick = ref(0)
const hiddenOuts = ref<string[]>([])
const outOptions = computed(() => {
  const s = sel.value
  if (!s?.out) return []
  const best = { name: s.out.name, gain: s.gain, terms: s.out.terms, why: s.reasons_out?.length ? s.reasons_out.map((r: any) => r.text) : (s.explain?.out ?? []), balance: s.explain?.balance ?? [], balance_value: s.balance?.value }
  return [best, ...(s.alternatives ?? [])].filter((o: any) => !hiddenOuts.value.includes(`${s.deck_id}|${o.name}`))
})
const chosenOut = computed(() => outOptions.value[Math.min(outPick.value, Math.max(0, outOptions.value.length - 1))] ?? null)
const outName = computed(() => chosenOut.value?.name ?? null)
const gainShown = computed(() => chosenOut.value?.gain ?? sel.value?.gain)
const outT = computed<any>(() => chosenOut.value?.terms ?? sel.value?.out?.terms ?? {})
watch(() => sel.value?.id, () => {
  outPick.value = 0
  const s = sel.value
  if (!s) return
  if (s.source?.status === 'copia_libre') pickVia('copia')
  else if (allowedDonors.value.length) pickVia('mover', allowedDonors.value[0].deck_id)
  else pickVia('comprar')
})
const donorNet = (d: any) => Math.round((d.net - (sel.value.gain - (gainShown.value ?? sel.value.gain))) * 10) / 10
const planLines = computed(() => {
  const s = sel.value
  if (!s) return []
  if (via.value === 'comprar') return [`${s.card} va a la lista de compras. ${short(s.deck)} no cambia hasta tenerla.`]
  const lines = []
  if (via.value === 'mover' && donorSel.value) {
    const back = outTo.value === 'donante' && outName.value ? outName.value : donorSel.value.basic_back
    lines.push(`${short(donorSel.value.deck)}: sale ${s.card}${back ? `, entra ${back}` : ''}`)
  }
  lines.push(`${short(s.deck)}: entra ${s.card}${outName.value ? `, sale ${outName.value}` : ''}`)
  if (outName.value && !(via.value === 'mover' && outTo.value === 'donante')) lines.push(`${outName.value} queda como copia libre`)
  return lines
})
const applyNow = () => act(() => adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'aplicar', via: via.value, out: outName.value, donorId: donorId.value, outTo: outTo.value } }),
  via.value === 'comprar' ? 'Agregada a la lista de compras.' : 'Aplicado: listas actualizadas. Falta el mismo cambio en Moxfield y en las cartas físicas.')
const keepOut = (name: string) => act(async () => {
  await adminCall(`/api/admin/decks/${sel.value.deck_id}/keep`, { body: { card: name, keep: true } })
  hiddenOuts.value.push(`${sel.value.deck_id}|${name}`); outPick.value = 0
}, `Listo: ${name} no se volverá a proponer para salir de ese mazo.`)
const notBetter = () => act(() => adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'no_mejora' } }), 'Anotado: ese cambio no vuelve y los parecidos bajan de puntaje.')
const discard = () => act(async () => { await adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'descartar', reason: reason.value } }); reason.value = '' }, 'Descartada: no vuelve mientras sus números no cambien.')
const later = () => act(() => adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'posponer', days: 7 } }), 'Pospuesta 7 días.')
const dislike = () => act(() => adminCall('/api/admin/prefs', { method: 'PUT', body: { card: sel.value.card, pref: 'no_me_gusta', reason: reason.value } }), `No me gusta: ${sel.value.card} no vuelve a aparecer en ningún mazo (se deshace en Ajustes).`)
const reopen = () => act(() => adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'reabrir' } }), 'Reabierta.')

// En celular la pestaña elegida puede quedar fuera de la vista: se desplaza hasta ella
onMounted(() => nextTick(() => document.querySelector('.tabs .tab.on')?.scrollIntoView({ inline: 'center', block: 'nearest' })))

// Secciones plegadas de abajo
const openBuy = ref(false), openFilt = ref(false)
watch(deckId, () => { openBuy.value = false; openFilt.value = false })
</script>

<template>
  <main class="wrap">
    <div class="head">
      <h1>Sugerencias</h1>
      <span class="row hgap">
        <select v-model="status" class="sel code" aria-label="Estado"><option v-for="[k, l] in FILTERS" :key="k" :value="k">{{ l }} {{ data.counts[k] ?? 0 }}</option></select>
        <AnalyzeButton />
        <NuxtLink to="/redistribuir" class="code lnk">Redistribuir →</NuxtLink>
      </span>
    </div>

    <nav class="tabs" aria-label="Mazos">
      <button v-for="d in tabDecks" :key="d.id" type="button" class="tab" :class="{ on: d.id === deckId }" :aria-current="d.id === deckId ? 'page' : undefined" @click="pickDeck(d.id)">
        <span class="pips"><i v-for="c in (d.identity || 'C').split('')" :key="c" :style="{ background: deckColors(c).accent }" /></span>
        <span class="code">{{ short(d.name) }} {{ countOf(d.id) }}</span>
      </button>
      <select v-if="otherDecks.length || (deck && !tabDecks.includes(deck))" class="sel code" aria-label="Otros mazos" :value="tabDecks.includes(deck) ? '' : deckId" @change="pickDeck(($event.target as HTMLSelectElement).value)">
        <option value="" disabled>+ otros mazos</option>
        <option v-for="d in data.decks.filter((x: any) => !tabDecks.includes(x))" :key="d.id" :value="d.id">{{ short(d.name) }} {{ countOf(d.id) }}</option>
      </select>
    </nav>

    <template v-if="deck">
      <div v-if="deck.plan" class="plan">
        <div v-for="[k, v] in planCells" :key="k" class="pcell"><span class="code muted">{{ k }}</span><span>{{ v }}</span></div>
        <NuxtLink :to="`/mazos/${deck.id}?tab=estrategia`" class="code lnk pedit">Editar plan →</NuxtLink>
      </div>
      <div v-else class="plan noplan">
        <span class="small">Sin plan guardado: las sugerencias de {{ short(deck.name) }} usan EDHREC y el texto de las cartas.</span>
        <NuxtLink :to="`/mazos/${deck.id}?tab=estrategia`" class="code lnk">Definir plan →</NuxtLink>
      </div>

      <div class="lhead">
        <h2>{{ list.length }} {{ list.length === 1 ? 'cambio' : 'cambios' }}</h2>
        <span class="small muted hide-sm">ordenados por ganancia{{ deck.plan ? ' · solo los que encajan con el plan' : '' }}</span>
        <span class="seg show">
          <button type="button" :class="{ on: show === 'todos' }" @click="show = 'todos'">Todos</button>
          <button type="button" :class="{ on: show === 'mias' }" @click="show = 'mias'">Con cartas propias</button>
          <button type="button" :class="{ on: show === 'comprar' }" @click="show = 'comprar'">Para comprar</button>
        </span>
      </div>
      <p v-if="msg && !sel" class="note ok" role="status">{{ msg }}</p>
      <p v-if="!list.length" class="note warn">No hay cambios en esta lista para {{ short(deck.name) }}. El análisis se recalcula cada mañana o con «Actualizar análisis».</p>

      <div class="rows">
        <article v-for="s in list" :key="s.id" class="srow" :class="{ open: s.id === openId }">
          <div class="line">
            <CardLink :name="s.card" :card="{ name: s.card, ...(s.cardInfo ?? {}) }" class="th"><img v-if="s.cardInfo?.oracleId" :src="`/img/small/${s.cardInfo.oracleId}`" alt="" loading="lazy" width="40" height="56"><span v-else class="ph" /></CardLink>
            <div class="nm"><b><CardLink :name="s.card" :card="{ name: s.card, ...(s.cardInfo ?? {}) }" /></b><span class="code src" :style="{ color: srcOf(s)[1] }">{{ srcOf(s)[0] }}</span></div>
            <span class="arr muted" aria-hidden="true">→</span>
            <template v-if="s.out">
              <CardLink :name="s.out.name" :card="{ name: s.out.name, oracleId: s.outImgs?.[s.out.name] ?? null }" class="th"><img v-if="s.outImgs?.[s.out.name]" :src="`/img/small/${s.outImgs[s.out.name]}`" alt="" loading="lazy" width="40" height="56"><span v-else class="ph" /></CardLink>
              <div class="nm"><span class="small muted">sale</span><b><CardLink :name="s.out.name" /></b></div>
            </template>
            <template v-else><span /><div class="nm small muted">llena un hueco</div></template>
            <span class="conf code" :style="{ color: conf(s)[1] }">{{ conf(s)[0] }}</span>
            <b class="gain num">{{ fmtNum(s.id === openId ? gainShown : s.gain, true) }}</b>
            <span class="btns">
              <button v-if="s.status === 'nueva' || s.status === 'pospuesta'" type="button" class="btn primary small" @click="openId === s.id || toggleRow(s)">Aplicar</button>
              <button type="button" class="btn small" :aria-expanded="s.id === openId" :aria-label="s.id === openId ? 'Cerrar detalle' : 'Ver detalle'" @click="toggleRow(s)">{{ s.id === openId ? '▴' : '▾' }}</button>
            </span>
          </div>
          <p class="why small"><span v-for="(r, k) in reasons(s)" :key="k" :class="r.ok ? 'ok' : 'no'">{{ r.ok ? '✓' : '✗' }} {{ r.text }}</span></p>

          <div v-if="s.id === openId && sel" class="detail">
            <div class="dcol">
              <template v-if="outOptions.length">
                <p class="code muted">Qué sale</p>
                <div class="outs" role="radiogroup" aria-label="Carta que sale">
                  <span v-for="(o, k) in outOptions" :key="o.name" class="outc" :class="{ on: chosenOut?.name === o.name }">
                    <button type="button" role="radio" :aria-checked="chosenOut?.name === o.name" @click="outPick = k"><b>{{ o.name }}</b> <span class="num">{{ fmtNum(o.gain, true) }}</span></button>
                    <button v-if="me?.admin" type="button" class="keep" :title="`No volver a proponer sacar ${o.name}`" @click="keepOut(o.name)">fijar</button>
                  </span>
                </div>
                <p v-if="chosenOut?.why?.length" class="small"><b>Por qué sale {{ chosenOut.name }}:</b> {{ chosenOut.why.join(' · ') }}</p>
                <p v-if="chosenOut?.balance?.length" class="small muted">{{ chosenOut.balance.join(' · ') }}</p>
              </template>
              <p v-else-if="s.out" class="small">Las opciones para sacar están fijadas: el próximo análisis propondrá otras.</p>
              <p v-if="(s.reasons ?? []).length > 2" class="small"><b>Además:</b> {{ s.reasons.slice(2).map((r: any) => r.text).join(' · ') }}</p>

              <button type="button" class="code lnk calc" :aria-expanded="showCalc" @click="showCalc = !showCalc">{{ showCalc ? '▴' : '▾' }} Cómo se calculó</button>
              <div v-if="showCalc" class="scroll">
                <table>
                  <thead><tr><th /><th class="r">{{ s.card }}</th><th v-if="s.out" class="r">{{ chosenOut?.name ?? s.out.name }}</th></tr></thead>
                  <tbody>
                    <tr v-if="s.in.plan"><td>Plan del mazo</td><td class="r num">{{ fmtNum(s.in.plan.score, true) }}</td><td v-if="s.out" class="r num">{{ fmtNum(outT.plan?.score ?? 0, true) }}</td></tr>
                    <tr><td>EDHREC (apoyo)</td><td class="r num">{{ s.in.edhrec ? fmtPct(s.in.inclusion) : 'sin dato' }}</td><td v-if="s.out" class="r num">{{ outT.edhrec ? fmtPct(outT.inclusion) : 'sin dato' }}</td></tr>
                    <tr><td>Activa al comandante</td><td class="r small">{{ (s.in.commander_tags ?? []).map((t: any) => t.label).join(', ') || '—' }}</td><td v-if="s.out" class="r small">{{ (outT.commander_tags ?? []).map((t: any) => t.label).join(', ') || '—' }}</td></tr>
                    <tr><td>Funciones</td><td :colspan="s.out ? 2 : 1" class="r num">{{ fmtNum(chosenOut?.balance_value ?? s.balance?.value, true) }}</td></tr>
                    <tr><td><b>Valor</b></td><td class="r num"><b>{{ fmtNum(s.in.core) }}</b></td><td v-if="s.out" class="r num"><b>{{ fmtNum(outT.core) }}</b></td></tr>
                  </tbody>
                </table>
                <p class="small muted">Ganancia = {{ s.calc }}</p>
              </div>
            </div>

            <div class="dcol">
              <p class="code muted">De dónde sale {{ s.card }}</p>
              <div v-if="s.source.status === 'preguntar'" class="ask small">
                <span>¿Hay otra copia libre de <b>{{ s.card }}</b>? Se recuerda.</span>
                <span class="row"><button class="btn small" type="button" @click="setCopy(1)">Sí</button><button class="btn small" type="button" @click="setCopy(0)">No</button></span>
              </div>
              <template v-else>
                <div class="opts" role="radiogroup" aria-label="De dónde sale la carta">
                  <button v-if="s.source.status === 'copia_libre'" type="button" role="radio" class="opt" :class="{ on: via === 'copia' }" :aria-checked="via === 'copia'" @click="pickVia('copia')">Copia libre <span class="small muted">nadie pierde nada</span></button>
                  <button v-for="d in allowedDonors" :key="d.deck_id" type="button" role="radio" class="opt" :class="{ on: via === 'mover' && donorId === d.deck_id }" :aria-checked="via === 'mover' && donorId === d.deck_id" @click="pickVia('mover', d.deck_id)">Mover desde {{ short(d.deck) }} <span class="num" :style="{ color: donorNet(d) > 0 ? 'var(--gd)' : 'var(--rd)' }">{{ fmtNum(donorNet(d), true) }}</span></button>
                  <button type="button" role="radio" class="opt" :class="{ on: via === 'comprar' }" :aria-checked="via === 'comprar'" @click="pickVia('comprar')">Comprar <span class="num">{{ fmtClp(s.buyClp) }}</span></button>
                </div>
                <div v-if="via === 'mover' && outName && donorSel?.x_back" class="row small" style="gap: 8px">
                  <span>¿Y {{ outName }}?</span>
                  <span class="seg"><button type="button" :class="{ on: outTo === 'libre' }" @click="outTo = 'libre'">Queda libre</button><button type="button" :class="{ on: outTo === 'donante' }" @click="outTo = 'donante'">Va a {{ short(donorSel.deck) }}</button></span>
                </div>
                <p v-for="d in blockedDonors" :key="'b' + d.deck_id" class="small muted">No se ofrece mover desde {{ short(d.deck) }}: {{ d.blocked ?? 'no conviene' }}.</p>
                <div v-if="via && (s.status === 'nueva' || s.status === 'pospuesta')" class="applybox">
                  <ul class="small"><li v-for="l in planLines" :key="l">{{ l }}</li></ul>
                  <button class="btn primary" type="button" @click="applyNow">{{ via === 'comprar' ? 'Agregar a compras' : 'Confirmar cambio' }}</button>
                </div>
              </template>
              <p v-if="msg" class="note ok" role="status">{{ msg }}</p>
              <p v-if="err" class="note err" role="alert">{{ err }}</p>
              <div v-if="s.status === 'nueva' || s.status === 'pospuesta'" class="acts">
                <input v-model="reason" class="reason" placeholder="Motivo (opcional)" aria-label="Motivo para descartar">
                <span class="row acts-b">
                  <button v-if="s.kind === 'directa' || s.kind === 'tierra'" class="code lnk rd" type="button" @click="notBetter">✕ No es mejora</button>
                  <button class="code lnk" type="button" @click="discard">Descartar</button>
                  <button class="code lnk" type="button" @click="later">Posponer 7d</button>
                  <button class="code lnk" type="button" title="No volver a sugerir esta carta en ningún mazo" @click="dislike">No me gusta</button>
                  <button v-if="s.source.status !== 'preguntar'" class="code lnk" type="button" @click="setCopy(null)">Cambiar copia libre</button>
                </span>
              </div>
              <div v-else class="row small"><span class="muted">Estado: {{ s.status }}{{ s.statusReason ? ` · ${s.statusReason}` : '' }}</span><button class="btn small" type="button" @click="reopen">Reabrir</button></div>
              <div v-if="s.history?.length || s.notes?.length" class="journal small">
                <p v-for="j in s.notes" :key="j.id">«{{ j.body }}» · {{ short(j.deck) }}</p>
                <p v-for="h in s.history" :key="h.created_at + h.card_name + h.deck">{{ h.direction === 'in' ? 'Entró' : 'Salió' }} {{ h.card_name }} · {{ short(h.deck) }} · {{ h.reason || 'sin motivo' }} · {{ fmtDate(h.created_at) }}</p>
              </div>
            </div>
          </div>
        </article>
      </div>

      <div class="folds">
        <section class="fold">
          <button type="button" class="fhead" :aria-expanded="openBuy" @click="openBuy = !openBuy"><b>Para comprar · mecánicas del plan</b><span class="code">{{ openBuy ? '▴' : '▾' }}</span></button>
          <p v-if="!openBuy" class="small muted">{{ deck.mechanics.length ? deck.mechanics.join(' · ') : 'Sin mecánicas clave elegidas' }}</p>
          <LazyMechanicsPanel v-else :deck-id="deck.id" :can-edit="!!me?.admin" />
        </section>
        <section v-if="deck.plan || deck.filtered.length" class="fold">
          <button type="button" class="fhead" :aria-expanded="openFilt" @click="openFilt = !openFilt"><b>Filtradas</b><span class="code">{{ deck.filtered.length }} {{ openFilt ? '▴' : '▾' }}</span></button>
          <p v-if="!openFilt" class="small muted">Cartas propias que no se proponen: van contra el plan o ya salieron de este mazo<template v-if="deck.filtered.length">. Ej.: <b>{{ deck.filtered[0].card }}</b> — {{ deck.filtered[0].reason }}</template>.</p>
          <table v-else>
            <tbody>
              <tr v-for="f in deck.filtered" :key="f.card"><td><CardLink :name="f.card" /></td><td class="small muted">{{ f.reason }}</td><td class="r num small hide-sm">{{ f.edhrec ? fmtPct(f.inclusion) : 'sin dato' }}</td></tr>
              <tr v-if="!deck.filtered.length"><td class="small muted">Ninguna (o el análisis con este plan aún no corre).</td></tr>
            </tbody>
          </table>
        </section>
      </div>
    </template>
  </main>
</template>

<style scoped>
.head { display: flex; align-items: flex-end; justify-content: space-between; gap: 12px 24px; flex-wrap: wrap; }
.hgap { gap: 14px; flex-wrap: wrap; }
.sel { min-height: 36px; border: 1px solid var(--ink); padding: 0 10px; background: var(--sf); }
.lnk { color: var(--ac); text-decoration: none; background: none; border: 0; padding: 0; cursor: pointer; font-size: 12px; }
.lnk:hover { text-decoration: underline; }
.lnk.rd { color: var(--rd); }
.tabs { display: flex; gap: 8px; margin-top: 18px; overflow-x: auto; padding-bottom: 2px; }
.tab { display: flex; align-items: center; gap: 6px; padding: 8px 14px; border: 1px solid var(--ink); background: none; cursor: pointer; color: var(--ink); white-space: nowrap; flex: none; }
.tab.on { background: var(--ink); color: var(--bg); }
.pips { display: flex; gap: 2px; }
.pips i { width: 9px; height: 9px; display: block; }
.plan { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)) auto; gap: 16px; border: 1px solid var(--ink); background: var(--sf); padding: 12px 16px; margin-top: 14px; }
.plan.noplan { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.pcell { display: flex; flex-direction: column; gap: 2px; font-size: 13px; min-width: 0; }
.pcell .code { font-size: 10px; }
.pedit { align-self: center; }
.lhead { display: flex; align-items: baseline; gap: 16px; margin-top: 22px; flex-wrap: wrap; }
.lhead h2 { margin: 0; }
.show { margin-left: auto; }
.rows { margin-top: 10px; border-bottom: 1px solid var(--ln); }
.srow { border-top: 1px solid var(--ln); }
.srow.open { border-top: 1px solid var(--ink); background: var(--sf); }
.line { display: grid; grid-template-columns: 40px minmax(0, 1fr) 20px 40px minmax(0, 1fr) 80px 70px auto; gap: 12px; align-items: center; padding: 12px 0 4px; }
.th { display: block; line-height: 0; }
.th img, .ph { display: block; width: 40px; height: 56px; border-radius: 3px; background: var(--ln); object-fit: cover; }
.nm { display: flex; flex-direction: column; min-width: 0; overflow-wrap: anywhere; }
.src { font-size: 10px; }
.arr { font-size: 18px; text-align: center; }
.conf { font-size: 11px; border: 1px solid currentColor; padding: 2px 6px; justify-self: start; }
.gain { color: var(--ac); font-size: 18px; text-align: right; }
.btns { display: flex; gap: 6px; justify-content: flex-end; }
.why { margin: 0 0 10px 52px; display: flex; gap: 4px 16px; flex-wrap: wrap; }
.why .ok { color: var(--gd); }
.why .no { color: var(--rd); }
.detail { display: grid; grid-template-columns: 1fr 1fr; gap: 28px; margin: 0 0 16px 52px; border-left: 3px solid var(--ac); padding: 4px 0 8px 16px; }
.dcol { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
.dcol p { margin: 0; }
.outs { display: flex; gap: 6px; flex-wrap: wrap; }
.outc { display: inline-flex; border: 1px solid var(--ln); }
.outc.on { border: 2px solid var(--ink); }
.outc button { all: unset; cursor: pointer; padding: 6px 10px; font-size: 13px; }
.outc .num { color: var(--ac); }
.outc .keep { font: 700 10px/1 var(--code); text-transform: uppercase; color: var(--mu); border-left: 1px solid var(--ln); padding: 6px 8px; }
.outc button:focus-visible { outline: 2px solid var(--ac); }
.calc { align-self: flex-start; margin-top: 4px; }
.opts { display: flex; flex-direction: column; border-top: 1px solid var(--ink); }
.opt { padding: 10px 0; border: 0; border-bottom: 1px solid var(--ln); background: none; text-align: left; cursor: pointer; display: flex; gap: 8px; align-items: baseline; font: inherit; color: var(--ink); }
.opt.on { font-weight: 700; box-shadow: inset 3px 0 0 var(--ink); padding-left: 10px; }
.ask { border-left: 3px solid var(--ac); padding: 6px 0 6px 12px; display: flex; flex-direction: column; gap: 8px; }
.applybox { border: 1px solid var(--ink); padding: 10px 12px; display: flex; flex-direction: column; gap: 8px; background: var(--bg); }
.applybox ul { margin: 0; padding-left: 18px; }
.acts { display: flex; flex-direction: column; gap: 8px; margin-top: 4px; }
.acts-b { gap: 8px 16px; flex-wrap: wrap; }
.reason { min-height: 36px; padding: 0 10px; border: 1px solid var(--ink); background: var(--bg); }
.journal { border-left: 3px solid var(--ink); padding-left: 10px; }
.folds { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; margin-top: 24px; align-items: start; }
.fold { border: 1px solid var(--ink); padding: 12px 16px; display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.fold p { margin: 0; }
.fhead { all: unset; cursor: pointer; display: flex; justify-content: space-between; gap: 12px; }
.fhead:focus-visible { outline: 2px solid var(--ac); }
.r { text-align: right; }
@media (max-width: 1000px) {
  .plan { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .folds { grid-template-columns: 1fr; }
}
@media (max-width: 700px) {
  .plan { grid-template-columns: 1fr 1fr; gap: 10px; }
  .pedit { grid-column: 1 / -1; justify-self: end; }
  .show { margin-left: 0; }
  .line { grid-template-columns: 34px minmax(0, 1fr) auto; grid-template-areas: 'ti ni ga' 'to no no' 'cf cf bt'; gap: 6px 10px; padding-top: 12px; }
  .line > :nth-child(1) { grid-area: ti; }
  .line > :nth-child(2) { grid-area: ni; }
  .line > :nth-child(3) { display: none; }
  .line > :nth-child(4) { grid-area: to; }
  .line > :nth-child(5) { grid-area: no; flex-direction: row; gap: 6px; align-items: baseline; }
  .line > .conf { grid-area: cf; align-self: center; }
  .line > .gain { grid-area: ga; }
  .line > .btns { grid-area: bt; }
  .th img, .ph { width: 34px; height: 48px; }
  .why { margin-left: 0; }
  .detail { grid-template-columns: 1fr; margin-left: 0; gap: 16px; }
}
</style>
