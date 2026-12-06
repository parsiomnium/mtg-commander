<script setup lang="ts">
useHead({ title: 'Sugerencias' })
const status = ref('nueva')
const { data, refresh } = await useFetch('/api/suggestions', { query: { status }, watch: [status], default: () => ({ suggestions: [] as any[], counts: {} as Record<string, number>, fx: null, lastRun: null }) })
const { data: me } = useMe()
const selId = ref<number | null>(null)
const sel = computed(() => data.value.suggestions.find((s: any) => s.id === selId.value) ?? data.value.suggestions[0] ?? null)
const decks = computed(() => [...new Set(data.value.suggestions.map((s: any) => s.deck))])
const deckFilter = ref('')
const list = computed(() => data.value.suggestions.filter((s: any) => !deckFilter.value || s.deck === deckFilter.value))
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
</script>

<template>
  <main class="wrap">
    <div class="between" style="align-items: flex-end">
      <div class="stack" style="gap: 6px">
        <h1>Sugerencias</h1>
        <p class="muted">Qué carta conviene agregar a cada mazo, cuál sale y de dónde sacarla. Calculadas {{ data.lastRun ? fmtDate(data.lastRun.started_at) : '—' }}.</p>
      </div>
      <label class="field" style="min-width: 200px">Mazo
        <select v-model="deckFilter"><option value="">Todos</option><option v-for="d in decks" :key="d" :value="d">{{ d }}</option></select>
      </label>
    </div>
    <div class="row">
      <button v-for="[k, l] in FILTERS" :key="k" type="button" class="btn" :class="{ soft: status === k }" @click="status = k; selId = null">{{ l }} ({{ data.counts[k] ?? 0 }})</button>
    </div>
    <p v-if="msg" class="note ok" role="status">{{ msg }}</p>
    <p v-if="err" class="note err" role="alert">{{ err }}</p>
    <p v-if="!list.length" class="note warn">No hay sugerencias en esta lista. El job diario las recalcula cada mañana.</p>

    <div v-else class="layout">
      <section class="stack" aria-label="Lista de sugerencias">
        <button v-for="s in list" :key="s.id" type="button" class="item" :class="{ on: sel?.id === s.id }" @click="selId = s.id; msg = ''; err = ''">
          <span class="between"><span class="row" style="flex-wrap: nowrap; gap: 8px"><img v-if="s.cardInfo?.oracleId" :src="`/img/art_crop/${s.cardInfo.oracleId}`" alt="" class="art" loading="lazy"><strong>{{ s.card }}</strong></span><span class="gain num">{{ fmtNum(s.gain, true) }}</span></span>
          <span class="small muted">→ {{ s.deck }} · {{ s.out ? `sale ${s.out.name}` : 'llena un hueco' }}</span>
          <span class="row"><span class="chip">{{ s.role_label }}</span><span class="chip" :class="{ ac: s.source.status === 'copia_libre' }">{{ s.source.status === 'copia_libre' ? 'tienes copia libre' : s.donors.length ? `copia en ${s.donors[0].deck}` : 'no la tienes' }}</span></span>
        </button>
      </section>

      <article v-if="sel" class="card detail">
        <div>
          <p class="small muted">{{ sel.role_label }} · {{ TIER_LABEL[sel.tier] }} (peso {{ sel.weight }}){{ sel.building ? ` · mazo en construcción ${sel.deck_total}/100` : '' }}</p>
          <h2 class="title">Agregar {{ sel.card }} a {{ sel.deck }}</h2>
        </div>
        <div class="boxes">
          <div class="box accent"><span class="small muted">Entra a</span><b>{{ sel.deck }}</b><span class="small muted">encaje {{ n(sel.in.fit) }}</span></div>
          <div class="box"><span class="small muted">Sale</span><b>{{ sel.out?.name ?? 'Nada' }}</b><span class="small muted">{{ sel.out ? `encaje ${n(sel.out.terms.fit)} · queda como copia libre` : 'llena un hueco del mazo' }}</span></div>
          <div class="box"><span class="small muted">Tus copias de {{ sel.card }}</span><b>{{ sel.donors.length ? sel.donors.map((d: any) => d.deck).join(', ') : 'Ningún mazo' }}</b><span class="small muted">{{ sel.source.status === 'copia_libre' ? `${sel.source.free_qty} libre(s)` : sel.source.status === 'sin_copia' ? 'sin copias libres' : 'copias libres: sin datos' }}</span></div>
        </div>

        <div class="pair">
          <CardTile :name="sel.card" :oracle-id="sel.cardInfo?.oracleId" :text="sel.cardInfo?.text" :type="sel.cardInfo?.type" size="normal">
            <span class="chip ac">Entra</span><PctBar :value="sel.in.inclusion" label="Inclusión en EDHREC" /><SynergyChip :value="sel.in.synergy" />
          </CardTile>
          <CardTile v-if="sel.out" :name="sel.out.name" :oracle-id="sel.outInfo?.oracleId" :text="sel.outInfo?.text" :type="sel.outInfo?.type" size="normal">
            <span class="chip warn">Sale</span><PctBar :value="sel.out.terms.inclusion" label="Inclusión en EDHREC" /><SynergyChip :value="sel.out.terms.synergy" />
          </CardTile>
        </div>

        <section class="stack">
          <h3>Por qué, con números</h3>
          <div class="scroll"><table>
            <thead><tr><th>Dato</th><th class="r">{{ sel.card }} en {{ sel.deck }}</th><th v-if="sel.out" class="r">{{ sel.out.name }} en {{ sel.deck }}</th></tr></thead>
            <tbody>
              <tr><td>Inclusión en EDHREC</td><td class="r num">{{ fmtPct(sel.in.inclusion) }}</td><td v-if="sel.out" class="r num">{{ fmtPct(sel.out.terms.inclusion) }}</td></tr>
              <tr><td>Sinergia</td><td class="r num">{{ fmtNum(sel.in.synergy, true) }}</td><td v-if="sel.out" class="r num">{{ fmtNum(sel.out.terms.synergy, true) }}</td></tr>
              <tr><td>Déficit de función</td><td class="r num">{{ sel.in.deficit.role ? `${n(sel.in.deficit.value)} (tiene ${sel.in.deficit.have}, prom. ${sel.in.deficit.avg})` : '0' }}</td><td v-if="sel.out" class="r num">{{ n(sel.out.terms.deficit.value) }}</td></tr>
              <tr><td><b>Encaje</b></td><td class="r num"><b>{{ n(sel.in.fit) }}</b></td><td v-if="sel.out" class="r num"><b>{{ n(sel.out.terms.fit) }}</b></td></tr>
            </tbody>
          </table></div>
          <p class="small muted">Encaje = {{ sel.weights.inclusion }} × inclusión + {{ sel.weights.synergy }} × sinergia + {{ sel.weights.deficit }} × déficit. Muestra: {{ sel.sample.num_decks }} mazos en EDHREC{{ sel.sample.small ? ' (pequeña: tómalo con cuidado)' : '' }}.</p>
          <div class="between total"><span>{{ sel.deck }}: {{ sel.calc }}</span><b class="num" style="color: var(--gd)">{{ fmtNum(sel.gain, true) }}</b></div>
        </section>

        <section class="stack">
          <h3>¿De dónde la sacas?</h3>
          <div v-if="sel.source.status === 'preguntar'" class="ask">
            <p>¿Tienes otra copia de <b>{{ sel.card }}</b> fuera de tus mazos? Se guarda y no vuelvo a preguntar por esta carta.</p>
            <div class="row">
              <button class="btn soft" type="button" :disabled="!me?.admin" @click="setCopy(1)">Sí, tengo una copia libre</button>
              <button class="btn" type="button" :disabled="!me?.admin" @click="setCopy(0)">No tengo</button>
            </div>
          </div>
          <div v-else-if="sel.source.status === 'copia_libre'" class="note ok stack" style="gap: 4px">
            <b>Usa tu copia libre · ganancia {{ fmtNum(sel.gain, true) }}</b>
            <span>{{ sel.donors.length ? `${sel.donors.map((d: any) => d.deck).join(', ')} conserva${sel.donors.length > 1 ? 'n' : ''} la suya.` : 'Ningún mazo pierde nada.' }}</span>
            <span class="row"><button class="btn primary" type="button" :disabled="!me?.admin" @click="apply('copia')">Aplicar con la copia libre</button><button class="btn link" type="button" :disabled="!me?.admin" @click="setCopy(null)">Cambiar respuesta</button></span>
          </div>
          <template v-else>
            <div class="options">
              <div class="box">
                <span class="small muted">Opción 1</span><b>Comprar</b>
                <span class="price num">{{ fmtClp(sel.buyClp) }}</span>
                <span class="small muted">{{ sel.buy?.source === 'cardkingdom' ? 'Card Kingdom, impresión más barata' : sel.buy ? 'Precio de respaldo (TCGplayer vía Scryfall)' : 'Sin precio todavía' }}. Ningún mazo pierde nada.</span>
                <span>Ganancia <b style="color: var(--gd)">{{ fmtNum(sel.gain, true) }}</b></span>
                <button class="btn" type="button" :disabled="!me?.admin" @click="apply('comprar')">Agregar a compras</button>
              </div>
              <div v-for="d in allowedDonors" :key="d.deck_id" class="box">
                <span class="small muted">Opción {{ 2 + allowedDonors.indexOf(d) }}</span><b>Mover desde {{ d.deck }}</b>
                <span class="price">Gratis</span>
                <span class="small muted">{{ d.deck }} pierde {{ sel.card }} (−{{ n(d.loss) }}){{ d.x_back ? ` y recibe ${sel.out?.name} (+${n(d.back)})` : '' }}.</span>
                <span>Ganancia neta <b :style="{ color: d.net > 0 ? 'var(--gd)' : 'var(--rd)' }">{{ fmtNum(d.net, true) }}</b></span>
                <button class="btn" type="button" :disabled="!me?.admin" @click="apply('mover')">Mover</button>
              </div>
            </div>
            <p v-for="d in blockedDonors" :key="'b' + d.deck_id" class="small muted">No se ofrece mover desde {{ d.deck }}: es un mazo Principal y {{ sel.deck }} es Secundario.</p>
            <button class="btn link" type="button" :disabled="!me?.admin" style="align-self: flex-start" @click="setCopy(null)">Cambiar respuesta sobre copias libres</button>
          </template>
        </section>

        <section class="stack">
          <h3>Tu historial con estas cartas</h3>
          <p v-if="!sel.history.length && !sel.notes.length" class="small muted">Sin cambios ni notas sobre estas cartas.</p>
          <div v-for="h in sel.history" :key="h.created_at + h.card_name + h.deck" class="between line">
            <span>{{ h.direction === 'in' ? 'Entró' : 'Salió' }} {{ h.card_name }} · {{ h.deck }}</span>
            <span class="small muted">{{ h.reason || 'sin motivo' }} · {{ fmtDate(h.created_at) }}</span>
          </div>
          <div v-for="j in sel.notes" :key="j.id" class="line"><span class="small muted">Nota · {{ j.deck }} · {{ fmtDate(j.created_at) }}</span><p style="white-space: pre-wrap">{{ j.body }}</p></div>
          <p class="small muted">Reddit (fase 2): aquí irán los hilos de r/EDH sobre esta carta con este comandante.</p>
        </section>

        <div v-if="sel.status === 'nueva' || sel.status === 'pospuesta'" class="row actions">
          <button class="btn" type="button" :disabled="!me?.admin" @click="later">Posponer 7 días</button>
          <input v-model="reason" class="reason" placeholder="Motivo para descartar (opcional)" aria-label="Motivo para descartar">
          <button class="btn" type="button" :disabled="!me?.admin" @click="discard">Descartar</button>
        </div>
        <div v-else class="row actions">
          <span class="small muted">Estado: {{ sel.status }}{{ sel.statusReason ? ` · ${sel.statusReason}` : '' }}</span>
          <button class="btn" type="button" :disabled="!me?.admin" @click="reopen">Reabrir</button>
        </div>
        <p v-if="!me?.admin" class="small muted">Para responder o aplicar, <a href="/editar">entra para editar</a>.</p>
      </article>
    </div>
  </main>
</template>

<style scoped>
.layout { display: flex; flex-wrap: wrap; gap: 20px; align-items: flex-start; }
.layout > section { flex: 1 1 300px; }
.detail { flex: 999 1 560px; gap: 22px; padding: 24px; }
.item { text-align: left; padding: 14px; border-radius: 12px; border: 1px solid var(--ln); background: var(--sf); display: flex; flex-direction: column; gap: 6px; cursor: pointer; }
.item.on { border: 2px solid var(--ac); }
.art { width: 44px; height: 32px; object-fit: cover; border-radius: 4px; flex: none; }
.gain { font-family: var(--display); font-weight: 700; color: var(--gd); }
.title { font-family: var(--display); font-size: 26px; margin-top: 4px; }
.boxes { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 10px; }
.options { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 10px; }
.box { padding: 14px; border-radius: 10px; border: 1px solid var(--ln); display: flex; flex-direction: column; gap: 4px; }
.box.accent { border: 2px solid var(--ac); background: var(--acs); }
.price { font-family: var(--display); font-size: 22px; font-weight: 700; }
.ask { padding: 16px; border-radius: 12px; border: 1px dashed var(--ac); display: flex; flex-direction: column; gap: 12px; }
.total { padding: 12px 14px; border-radius: 10px; background: var(--bg); }
.line { padding: 8px 0; border-bottom: 1px solid var(--ln); font-size: 14px; }
.actions { padding-top: 10px; border-top: 1px solid var(--ln); }
.reason { flex: 1 1 200px; min-height: 44px; padding: 0 12px; border-radius: 10px; border: 1px solid var(--ln); background: var(--sf); }
.r { text-align: right; }
.pair { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 260px), 1fr)); gap: 10px; }
</style>
