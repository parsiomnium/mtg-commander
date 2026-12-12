<script setup lang="ts">
useHead({ title: 'Sugerencias' })
const status = ref('nueva')
const { data, refresh } = await useApi('/api/suggestions', { query: { status }, watch: [status], default: () => ({ suggestions: [] as any[], counts: {} as Record<string, number>, fx: null, lastRun: null }) })
const { data: me } = useMe()
const mode = useCookie<'una' | 'global'>('vista_sugerencias', { default: () => 'una' })
const deckFilter = ref('')
const decks = computed(() => [...new Set(data.value.suggestions.map((s: any) => s.deck))])
const roleFilter = ref('')
const roleOptions = computed(() => [...new Set(data.value.suggestions.flatMap((s: any) => s.roles_in?.length ? s.roles_in : ['Sin función']))].sort())
const list = computed(() => data.value.suggestions.filter((s: any) => (!deckFilter.value || s.deck === deckFilter.value)
  && (!roleFilter.value || (s.roles_in?.length ? s.roles_in : ['Sin función']).includes(roleFilter.value))))
const KIND_STYLE: Record<string, string> = { falta: 'var(--gd)', sobra: 'var(--ac)', mejora: 'var(--mu)', otra: 'var(--mu)', directa: 'var(--ac)', tierra: 'var(--gd)', revisar: 'var(--mu)' }
function kindText(s: any) {
  if (!s.kind) return ''
  if (s.kind === 'falta') return `Falta ${s.kind_roles.join(', ')}`
  if (s.kind === 'sobra') return `Baja ${s.kind_roles.join(', ')} (sobra)`
  if (s.kind === 'directa') return `Mejora directa${s.confidence === 'revisar' ? ' (revisar)' : ''} · ${(s.direct ?? []).join(', ')}`
  if (s.kind === 'tierra') return `Mejora de tierra · ${(s.direct ?? []).join(', ')}`
  if (s.kind === 'mejora') return `Mejor ${s.kind_roles.join(', ')} · misma cantidad`
  return 'Mejora general'
}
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
// Aplicar: eliges de dónde sale la carta (copia libre, otro mazo o compra), ves el resumen y aplicas.
const via = ref<'' | 'copia' | 'mover' | 'comprar'>('')
const donorId = ref<number | null>(null)
const outTo = ref<'libre' | 'donante'>('libre')
const donorSel = computed(() => (sel.value?.donors ?? []).find((d: any) => d.deck_id === donorId.value) ?? null)
// Antes del watch inmediato (si no, falla en el servidor al abrir /sugerencias directo)
const allowedDonors = computed(() => (sel.value?.donors ?? []).filter((d: any) => d.allowed))
const blockedDonors = computed(() => (sel.value?.donors ?? []).filter((d: any) => !d.allowed))
function pickVia(v: 'copia' | 'mover' | 'comprar', d: number | null = null) { via.value = v; donorId.value = d; outTo.value = 'libre' }
watch(() => [sel.value?.id, sel.value?.source?.status], () => {
  const s = sel.value
  if (!s) return
  if (s.source?.status === 'copia_libre') pickVia('copia')
  else if (allowedDonors.value.length) pickVia('mover', allowedDonors.value[0].deck_id)
  else pickVia('comprar')
}, { immediate: true })
const planLines = computed(() => {
  const s = sel.value, short = (d: string) => d.split(',')[0]
  if (!s) return []
  if (via.value === 'comprar') return [`${s.card} va a la lista de compras. ${short(s.deck)} no cambia hasta que la tengas.`]
  const lines = []
  if (via.value === 'mover' && donorSel.value) {
    const back = outTo.value === 'donante' && outName.value ? outName.value : donorSel.value.basic_back
    lines.push(`${short(donorSel.value.deck)}: sale ${s.card}${back ? `, entra ${back}` : ''}`)
  }
  lines.push(`${short(s.deck)}: entra ${s.card}${outName.value ? `, sale ${outName.value}` : ''}`)
  if (outName.value && !(via.value === 'mover' && outTo.value === 'donante')) lines.push(`${outName.value} queda como copia libre`)
  lines.push('Se guarda como versión nueva en el historial de cada mazo')
  return lines
})
const applyNow = () => act(async () => {
  const r: any = await adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'aplicar', via: via.value, out: outName.value, donorId: donorId.value, outTo: outTo.value } })
  return r
}, via.value === 'comprar' ? 'Agregada a la lista de compras.' : 'Aplicado: listas actualizadas. Haz el mismo cambio en Moxfield y con las cartas físicas.')
// Opciones para sacar: la mejor y hasta 2 más. Puedes elegir otra o marcar «me gusta, no la saques».
const outPick = ref(0)
const hiddenOuts = ref<string[]>([])
watch(() => sel.value?.id, () => { outPick.value = 0 })
const outOptions = computed(() => {
  const s = sel.value
  if (!s?.out) return []
  const best = { name: s.out.name, gain: s.gain, terms: s.out.terms, why: s.explain?.out ?? [], balance: s.explain?.balance ?? [], balance_value: s.balance?.value }
  return [best, ...(s.alternatives ?? [])].filter((o: any) => !hiddenOuts.value.includes(`${s.deck_id}|${o.name}`))
})
const chosenOut = computed(() => outOptions.value[Math.min(outPick.value, Math.max(0, outOptions.value.length - 1))] ?? null)
const outName = computed(() => chosenOut.value?.name ?? null)
const gainShown = computed(() => chosenOut.value?.gain ?? sel.value?.gain)
const outT = computed<any>(() => chosenOut.value?.terms ?? sel.value?.out?.terms ?? {})
function outThemeInc(t: any) {
  if (!chosenOut.value || chosenOut.value.name === sel.value?.out?.name) return t.out_inclusion == null ? '—' : fmtPct(t.out_inclusion)
  const h = (outT.value.themes ?? []).find((x: any) => x.name === t.name)
  return h ? fmtPct(h.inclusion) : '—'
}
const donorNet = (d: any) => Math.round((d.net - (sel.value.gain - (gainShown.value ?? sel.value.gain))) * 10) / 10
const keepOut = (name: string) => act(async () => {
  await adminCall(`/api/admin/decks/${sel.value.deck_id}/keep`, { body: { card: name, keep: true } })
  hiddenOuts.value.push(`${sel.value.deck_id}|${name}`); outPick.value = 0
}, `Listo: ${name} no se volverá a proponer para salir de ese mazo.`)
const notBetter = () => act(async () => { await adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'no_mejora' } }) }, 'Anotado: ese cambio no vuelve y los parecidos bajan de puntaje.')
const discard = () => act(async () => { await adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'descartar', reason: reason.value } }); reason.value = '' }, 'Descartada: no vuelve mientras sus números no cambien.')
const later = () => act(() => adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'posponer', days: 7 } }), 'Pospuesta 7 días.')
const dislike = () => act(() => adminCall('/api/admin/prefs', { method: 'PUT', body: { card: sel.value.card, pref: 'no_me_gusta', reason: reason.value } }), `No me gusta: ${sel.value.card} no vuelve a aparecer en ningún mazo (se deshace en Ajustes).`)
const reopen = () => act(() => adminCall(`/api/admin/suggestions/${sel.value.id}`, { body: { action: 'reabrir' } }), 'Reabierta.')
const n = (v: number | null | undefined) => fmtNum(v)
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
        <NuxtLink to="/redistribuir" class="seglink">Redistribuir →</NuxtLink>
      </div>
    </div>
    <div class="row filters">
      <span class="seg">
        <button v-for="[k, l] in FILTERS" :key="k" type="button" :class="{ on: status === k }" @click="status = k; idx = 0">{{ l }} {{ data.counts[k] ?? 0 }}</button>
      </span>
      <span class="row"><select v-model="roleFilter" class="deckf code" aria-label="Filtrar por función" @change="idx = 0"><option value="">Todas las funciones</option><option v-for="r in roleOptions" :key="r" :value="r">{{ r }}</option></select><select v-model="deckFilter" class="deckf code" aria-label="Filtrar por mazo" @change="idx = 0"><option value="">Todos los mazos</option><option v-for="d in decks" :key="d" :value="d">{{ d }}</option></select></span>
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
              <td><b><CardLink :name="s.card" /></b> <span v-for="r in s.roles_in ?? []" :key="r" class="chip">{{ r }}</span><span v-if="s.kind" class="small gsub" :style="{ color: KIND_STYLE[s.confidence === 'revisar' ? 'revisar' : s.kind] }">{{ kindText(s) }}</span><span class="small muted gsub"><template v-if="s.out">sale <CardLink :name="s.out.name" /></template><template v-else>llena un hueco</template></span></td>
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
        <p class="code" :style="{ color: ink(sel.deck_identity ?? '') }">Entra en {{ sel.deck.split(',')[0] }} · {{ sel.roles_in?.length ? sel.roles_in.join(' + ') : sel.role_label }}<template v-if="sel.in.deficit.role"> · el mazo tiene {{ sel.in.deficit.have }}/{{ sel.in.deficit.avg }}</template></p>
        <p v-if="sel.kind" class="kindtag" :style="{ borderColor: KIND_STYLE[sel.kind], color: KIND_STYLE[sel.kind] }">{{ kindText(sel) }}<template v-if="sel.kind === 'mejora'"> · reemplaza una carta de la misma función por una mejor; no suma {{ sel.kind_roles.join(', ') }}</template></p>
        <h2 class="ptitle"><CardLink :name="sel.card" :card="{ name: sel.card, ...(sel.cardInfo ?? {}) }" /></h2>
        <div v-if="outOptions.length" class="outs">
          <p class="code muted">¿Cuál sale? · elige una</p>
          <div class="outopts" role="radiogroup" aria-label="Carta que sale">
            <div v-for="(o, k) in outOptions" :key="o.name" class="outopt" :class="{ on: chosenOut?.name === o.name }">
              <div class="orow">
              <CardLink :name="o.name" :card="{ name: o.name, oracleId: sel.outImgs?.[o.name] ?? null }" :list="outOptions.map((x: any) => ({ name: x.name, oracleId: sel.outImgs?.[x.name] ?? null }))">
                <img v-if="sel.outImgs?.[o.name]" :src="`/img/small/${sel.outImgs[o.name]}`" alt="" class="othumb" loading="lazy" width="40" height="56"><span v-else class="othumb ph" />
              </CardLink>
              <button type="button" class="opick" role="radio" :aria-checked="chosenOut?.name === o.name" @click="outPick = k">
                <b>{{ o.name }}</b><span class="num">{{ fmtNum(o.gain, true) }}</span>
                <span class="small muted">{{ k === 0 ? 'la que más mejora' : (o.why?.[0] ?? '') }}</span>
              </button>
              </div>
              <button v-if="me?.admin" type="button" class="keepl" :title="`No volver a proponer sacar ${o.name}`" @click="keepOut(o.name)">Me gusta, no la saques</button>
            </div>
          </div>
          <p class="small muted">La que sale queda como copia libre.</p>
        </div>
        <p v-else-if="sel.out" class="outline">Las opciones para sacar de este mazo están marcadas como elegidas a propósito: el próximo análisis propondrá otras.</p>
        <p v-else class="outline">No sale ninguna: llena un hueco ({{ sel.deck_total }}/100).</p>
        <div v-if="sel.explain" class="why">
          <p v-if="sel.explain.in.length"><b>Entra porque</b> {{ sel.explain.in.join(' · ') }}.</p>
          <p v-if="chosenOut?.why?.length"><b>Sale {{ chosenOut.name }} porque</b> {{ chosenOut.why.join(' · ') }}.</p>
          <p v-if="chosenOut?.balance?.length"><b>Funciones de {{ sel.deck.split(',')[0] }}:</b> {{ chosenOut.balance.join(' · ') }}</p>
        </div>
        <div class="gainrow"><span class="h gain">{{ fmtNum(gainShown, true) }}</span><span class="code muted">Ganancia en {{ sel.deck.split(',')[0] }}</span></div>
        <div class="scroll"><table>
          <thead><tr><th>Por qué</th><th class="r">{{ sel.card }}</th><th v-if="sel.out" class="r">{{ chosenOut?.name ?? sel.out.name }}</th><th>Fuente</th></tr></thead>
          <tbody>
            <tr><td>Inclusión en mazos del comandante</td><td class="r num">{{ fmtPct(sel.in.inclusion) }}</td><td v-if="sel.out" class="r num">{{ fmtPct(outT.inclusion) }}</td><td><span class="chip">EDHREC</span></td></tr>
            <tr v-for="t in sel.themes ?? []" :key="t.theme"><td>Inclusión en mazos <b>{{ t.name }}</b> (estrategia elegida)</td><td class="r num">{{ t.inclusion == null ? '—' : fmtPct(t.inclusion) }}</td><td v-if="sel.out" class="r num">{{ outThemeInc(t) }}</td><td><span class="chip">EDHREC</span></td></tr>
            <tr><td>Sinergia</td><td class="r"><SynergyChip :value="sel.in.synergy" show-number /></td><td v-if="sel.out" class="r"><SynergyChip :value="outT.synergy" show-number /></td><td><span class="chip">EDHREC</span></td></tr>
            <template v-if="sel.in.core != null">
              <tr><td>Sirve a la estrategia del mazo</td><td class="r small">{{ stratText(sel.in) }}</td><td v-if="sel.out" class="r small">{{ stratText(outT) }}</td><td><span class="chip">EDHREC · texto</span></td></tr>
              <tr><td>Activa al comandante</td><td class="r small">{{ sel.in.commander_tags.map((t: any) => t.label).join(', ') || '—' }}</td><td v-if="sel.out" class="r small">{{ (outT.commander_tags ?? []).map((t: any) => t.label).join(', ') || '—' }}</td><td><span class="chip">Texto</span></td></tr>
              <tr><td>Balance de funciones</td><td :colspan="sel.out ? 2 : 1" class="r num">{{ fmtNum(chosenOut?.balance_value ?? sel.balance.value, true) }}</td><td><span class="chip">Rangos</span></td></tr>
              <tr><td><b>Valor</b></td><td class="r num"><b>{{ n(sel.in.core) }}</b></td><td v-if="sel.out" class="r num"><b>{{ n(outT.core) }}</b></td><td><span class="chip">Motor</span></td></tr>
            </template>
            <template v-else>
              <tr><td>Déficit de función</td><td class="r num">{{ n(sel.in.deficit.value) }}</td><td v-if="sel.out" class="r num">{{ n(outT.deficit?.value) }}</td><td><span class="chip">Scryfall</span></td></tr>
              <tr><td><b>Encaje</b></td><td class="r num"><b>{{ n(sel.in.fit) }}</b></td><td v-if="sel.out" class="r num"><b>{{ n(outT.fit) }}</b></td><td><span class="chip">Motor</span></td></tr>
            </template>
          </tbody>
        </table></div>
        <p v-if="sel.in.core != null" class="small muted">Valor = {{ sel.weights.inclusion }} × inclusión + {{ sel.weights.synergy }} × sinergia + {{ sel.weights.strategy }} × estrategia + {{ sel.weights.commander }} si activa al comandante{{ sel.weights.role ? ` + ${sel.weights.role} si cumple una función` : '' }}. Poco jugada o sin dato en EDHREC cuenta como {{ sel.weights.neutral }} %. Ganancia = {{ sel.calc }} · muestra {{ sel.sample.num_decks }} mazos{{ sel.sample.small ? ' (pequeña)' : '' }}</p>
        <p v-else class="small muted">Encaje = {{ sel.weights.inclusion }} × inclusión + {{ sel.weights.synergy }} × sinergia + {{ sel.weights.deficit }} × déficit · {{ sel.calc }} · muestra {{ sel.sample.num_decks }} mazos{{ sel.sample.small ? ' (pequeña)' : '' }}</p>

        <div v-if="sel.history.length || sel.notes.length" class="journal">
          <p class="code muted">Bitácora e historial del mazo · no cambia el puntaje</p>
          <p v-for="j in sel.notes" :key="j.id" class="small">«{{ j.body }}» · {{ j.deck }}</p>
          <p v-for="h in sel.history" :key="h.created_at + h.card_name + h.deck" class="small">{{ h.direction === 'in' ? 'Entró' : 'Salió' }} {{ h.card_name }} · {{ h.deck }} · {{ h.reason || 'sin motivo' }} · {{ fmtDate(h.created_at) }}</p>
        </div>
      </div>

      <div class="side">
        <p class="code muted">¿De dónde sale la carta?</p>
        <div v-if="sel.source.status === 'preguntar'" class="ask">
          <span>¿Hay otra copia libre de <b>{{ sel.card }}</b>? Se recuerda.</span>
          <span class="row"><button class="btn soft" type="button" @click="setCopy(1)">Sí, tengo</button><button class="btn" type="button" @click="setCopy(0)">No tengo</button></span>
        </div>
        <template v-else>
          <div class="opts" role="radiogroup" aria-label="De dónde sale la carta">
            <button v-if="sel.source.status === 'copia_libre'" type="button" role="radio" class="opt" :class="{ on: via === 'copia' }" :aria-checked="via === 'copia'" @click="pickVia('copia')"><b>Usar mi copia libre</b><span class="small muted">nadie pierde nada</span></button>
            <button v-for="d in allowedDonors" :key="d.deck_id" type="button" role="radio" class="opt" :class="{ on: via === 'mover' && donorId === d.deck_id }" :aria-checked="via === 'mover' && donorId === d.deck_id" @click="pickVia('mover', d.deck_id)"><b>Mover desde {{ d.deck.split(',')[0] }} <span class="num" :style="{ color: donorNet(d) > 0 ? 'var(--gd)' : 'var(--rd)' }">{{ fmtNum(donorNet(d), true) }}</span></b><span class="small muted">ganancia neta de los dos mazos · gratis</span><span v-if="d.balance_text?.length" class="small muted">{{ d.deck.split(',')[0] }}: {{ d.balance_text.join(' · ') }}</span></button>
            <button type="button" role="radio" class="opt" :class="{ on: via === 'comprar' }" :aria-checked="via === 'comprar'" @click="pickVia('comprar')"><b>Comprar <span class="num">{{ fmtClp(sel.buyClp) }}</span></b><span class="small muted">va a la lista de compras · el mazo no cambia aún</span></button>
          </div>
          <div v-if="via === 'mover' && outName && donorSel?.x_back" class="outto">
            <span class="small">¿Y {{ outName }}?</span>
            <span class="seg"><button type="button" :class="{ on: outTo === 'libre' }" @click="outTo = 'libre'">Queda libre</button><button type="button" :class="{ on: outTo === 'donante' }" @click="outTo = 'donante'">Va a {{ donorSel.deck.split(',')[0] }}</button></span>
          </div>
          <div v-if="via && (sel.status === 'nueva' || sel.status === 'pospuesta')" class="applybox">
            <p class="small"><b>Se hará:</b></p>
            <ul class="small">
              <li v-for="l in planLines" :key="l">{{ l }}</li>
            </ul>
            <button class="btn primary" type="button" @click="applyNow">{{ via === 'comprar' ? 'Agregar a compras' : 'Aplicar cambio' }}</button>
          </div>
          <button v-if="sel.source.status !== 'preguntar'" class="btn link" type="button" @click="setCopy(null)">Cambiar respuesta sobre la copia libre</button>
        </template>
        <p v-for="d in blockedDonors" :key="'b' + d.deck_id" class="small muted">No se ofrece mover desde {{ d.deck.split(',')[0] }}: {{ d.blocked ?? 'no conviene' }}.</p>

        <div v-if="sel.status === 'nueva' || sel.status === 'pospuesta'" class="actions">
          <input v-model="reason" class="reason" placeholder="Motivo para descartar (opcional)" aria-label="Motivo para descartar">
          <div class="two"><button class="btn" type="button" @click="later">Posponer 7d</button><button class="btn" type="button" @click="discard">Descartar</button></div>
          <button v-if="sel.kind === 'directa' || sel.kind === 'tierra'" class="btn" type="button" @click="notBetter">No es mejora</button>
          <button class="btn" type="button" title="No volver a sugerir esta carta en ningún mazo" @click="dislike">No me gusta esta carta</button>
        </div>
        <div v-else class="actions"><span class="small muted">Estado: {{ sel.status }}{{ sel.statusReason ? ` · ${sel.statusReason}` : '' }}</span><button class="btn" type="button" @click="reopen">Reabrir</button></div>
        <p v-if="!me?.admin" class="small muted">Al tocar un botón se pide la clave del perfil una vez y se vuelve aquí.</p>

        <div class="between navrow">
          <button type="button" class="code navb" :disabled="idx === 0" @click="go(-1)">← Anterior</button>
          <button type="button" class="code navb nx" :disabled="idx >= list.length - 1" @click="go(1)">Siguiente →</button>
        </div>
        <template v-if="queue.length">
          <p class="code muted" style="margin-top: 8px">Siguen</p>
          <table class="queue">
            <tbody>
              <tr v-for="(q, k) in queue.slice(0, 4)" :key="q.id" tabindex="0" @click="go(k + 1)" @keydown.enter="go(k + 1)">
                <td class="code muted">{{ pad(idx + k + 2) }}</td><td><b><CardLink :name="q.card" /></b></td>
                <td class="code" :style="{ color: ink(q.deck_identity ?? '') }">→ {{ q.deck.split(',')[0] }}<span v-if="q.kind" class="small gsub" :style="{ color: KIND_STYLE[q.kind], textTransform: 'none', letterSpacing: 0 }">{{ kindText(q) }}</span></td>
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
.seglink { font: 700 12px/1 var(--code); text-transform: uppercase; letter-spacing: .05em; color: var(--ac); align-self: center; text-decoration: none; }
.seglink:hover { text-decoration: underline; }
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
.outs { display: flex; flex-direction: column; gap: 6px; }
.outopts { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 180px), 1fr)); gap: 8px; }
.outopt { border: 1px solid var(--ln); display: flex; flex-direction: column; }
.outopt.on { border: 2px solid var(--ink); }
.orow { display: flex; gap: 10px; align-items: flex-start; padding: 8px 0 0 10px; }
.orow > :first-child { flex: none; }
.othumb { display: block; width: 40px; height: 56px; border-radius: 3px; background: var(--ln); }
.orow > .opick { all: unset; cursor: pointer; padding: 0 10px 8px 0; display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1; }
.orow > .opick:focus-visible { outline: 2px solid var(--ac); }
.outopt > button:first-child { all: unset; cursor: pointer; padding: 8px 10px; display: flex; flex-direction: column; gap: 2px; }
.outopt > button:first-child:focus-visible { outline: 2px solid var(--ac); }
.outopt .num { color: var(--ac); font-weight: 700; }
.keepl { border: 0; border-top: 1px solid var(--ln); background: transparent; font: 700 11px/1 var(--code); text-transform: uppercase; letter-spacing: .04em; padding: 8px 10px; cursor: pointer; text-align: left; color: var(--mu); }
.keepl:hover { color: var(--ink); background: var(--sf); }
.kindtag { margin: 0; align-self: flex-start; border: 1px solid; padding: 3px 8px; font-size: 14px; }
.opt.on { border: 2px solid var(--ink); }
.outto { display: flex; flex-direction: column; gap: 6px; }
.applybox { border: 1px solid var(--ink); padding: 10px 12px; display: flex; flex-direction: column; gap: 6px; background: var(--sf); }
.applybox ul { margin: 0; padding-left: 18px; }
.applybox p { margin: 0; }
</style>
