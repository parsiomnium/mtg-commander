<script setup lang="ts">
// Revisión de Claude dentro de Avisos: filas cortas (salen, cambios, entran), «se quedan», preguntas con opciones.
// Tocar una fila abre el motivo completo. ✓ aplica, ✕ dice que no (motivo opcional). Claude lee todo en la próxima revisión.
const props = defineProps<{ deckId: number, canEdit: boolean, total?: number, area?: string, areaLabel?: string }>()
const emit = defineEmits<{ changed: [] }>()
const { data, refresh } = await useFetch<any>(() => `/api/decks/${props.deckId}/review`, { key: `review-${props.deckId}`, server: false, lazy: true })
const cardView = useCardView()
const busy = ref<number | null>(null), msg = ref(''), err = ref('')
const open = ref<number | null>(null), noFor = ref<number | null>(null), noText = ref('')
const reqOpen = ref(false), reqNote = ref(''), reqBusy = ref(false)

const rv = computed(() => data.value?.latest)
const items = computed<any[]>(() => (rv.value?.items ?? []).filter((i: any) => !props.area || i.area === props.area || (props.area === 'mana' && i.area === 'tierras')))
const groups = computed(() => [
  { key: 'sale', label: 'Salen', rows: items.value.filter(i => i.kind === 'sale') },
  { key: 'cambio', label: 'Cambios', rows: items.value.filter(i => i.kind === 'cambio') },
  { key: 'entra', label: 'Entran', rows: items.value.filter(i => i.kind === 'entra') },
].filter(g => g.rows.length))
// En la vista general, «Se quedan» = notas con carta; las notas de área sin carta se ven en Funciones / Base de maná
const stays = computed(() => items.value.filter(i => i.kind === 'nota' && (props.area || i.cardIn)))
const pending = computed(() => items.value.filter(i => i.status === 'pendiente' && i.kind !== 'nota'))
const freePending = computed(() => pending.value.filter(i => i.kind === 'sale' || !i.src || i.src === 'libre' || i.src === 'basica'))
const after = computed(() => (props.total ?? 100) + pending.value.filter(i => i.kind === 'entra').length - pending.value.filter(i => i.kind === 'sale').length)
const list = computed(() => items.value.flatMap(i => [i.cardIn && { name: i.cardIn, oracleId: i.inOracle }, i.cardOut && { name: i.cardOut, oracleId: i.outOracle }]).filter(Boolean))
const show = (name: string, oracleId: string | null) => cardView.open({ name, oracleId }, list.value)
const main = (i: any) => i.kind === 'sale' ? { name: i.cardOut, oracle: i.outOracle } : { name: i.cardIn, oracle: i.inOracle }
const sub = (i: any) => [i.kind === 'cambio' && `por ${i.cardOut}`, i.short, i.src === 'compra' ? (i.clp ? fmtClp(i.clp) : 'comprar') : i.src?.startsWith('mazo:') ? 'de otro mazo' : null].filter(Boolean).join(' · ')
const DONE: Record<string, string> = { aplicada: 'Aplicada', rechazada: 'No', en_compras: 'En Compras' }

async function call(fn: () => Promise<any>, id: number | null, changed = false) {
  busy.value = id ?? -1; msg.value = ''; err.value = ''
  try {
    const r = await fn()
    if (r?.reminder) msg.value = r.reminder
    noFor.value = null; noText.value = ''
    await refresh()
    if (changed) emit('changed')
  } catch (e: any) { err.value = e?.message || 'No se pudo guardar' }
  busy.value = null
}
const act = (i: any, action: string, text?: string) => call(() => adminCall(`/api/admin/reviews/${i.id}`, { body: { action, text } }), i.id, action === 'aplicar' || (action === 'deshacer' && i.status === 'aplicada'))
const answer = (idx: number, value: string) => call(() => adminCall('/api/admin/reviews/answer', { body: { reviewId: rv.value.id, idx, value: rv.value.answers[idx] === value ? null : value } }), null)
const applyFree = () => call(() => adminCall('/api/admin/reviews/apply-free', { body: { reviewId: rv.value.id } }), null, true)
async function request() {
  reqBusy.value = true; err.value = ''
  try { await adminCall(`/api/admin/decks/${props.deckId}/review-request`, { body: { note: reqNote.value || undefined } }); reqOpen.value = false; reqNote.value = ''; await refresh() } catch (e: any) { err.value = e?.message || 'No se pudo pedir' }
  reqBusy.value = false
}
</script>

<template>
  <div v-if="area" class="crev carea">
    <span class="code small alabel">Recomendación de Claude</span>
    <p v-if="msg" class="note ok" role="status">{{ msg }}</p>
    <p v-if="err" class="note err" role="alert">{{ err }}</p>
    <template v-if="rv && items.length">
      <div v-for="g in groups" :key="g.key" class="rgroup">
        <div v-for="i in g.rows" :key="i.id" class="rrow" :class="{ done: i.status !== 'pendiente' }">
          <div class="rline">
            <span class="thumbs">
              <button v-if="i.kind === 'cambio'" type="button" class="th" :aria-label="`Ver ${i.cardOut}`" @click="show(i.cardOut, i.outOracle)"><img v-if="i.outOracle" :src="`/img/small/${i.outOracle}`" alt="" width="34" height="47" loading="lazy"><span v-else class="ph" /></button>
              <span v-if="i.kind === 'cambio'" class="muted arr" aria-hidden="true">→</span>
              <button type="button" class="th" :aria-label="`Ver ${main(i).name}`" @click="show(main(i).name, main(i).oracle)"><img v-if="main(i).oracle" :src="`/img/small/${main(i).oracle}`" alt="" width="34" height="47" loading="lazy"><span v-else class="ph" /></button>
            </span>
            <button type="button" class="rtext" @click="open = open === i.id ? null : i.id">
              <b :style="{ color: i.kind === 'sale' ? 'var(--rd)' : 'var(--ink)' }">{{ i.kind === 'sale' ? '− ' : i.kind === 'entra' ? '+ ' : '' }}{{ main(i).name }}</b>
              <span class="small muted">{{ sub(i) }}</span>
              <span class="code small why">{{ open === i.id ? 'Ocultar ▴' : 'Por qué ▾' }}</span>
            </button>
            <span class="rbtn">
              <template v-if="i.status === 'pendiente' && canEdit">
                <button type="button" class="ib ok" :disabled="busy === i.id" :aria-label="i.src === 'compra' ? `Comprar ${main(i).name}` : 'Aplicar'" @click="act(i, 'aplicar')">{{ i.src === 'compra' ? '🛒' : '✓' }}</button>
                <button type="button" class="ib" :disabled="busy === i.id" aria-label="No" @click="noFor = noFor === i.id ? null : i.id">✕</button>
              </template>
              <template v-else-if="i.status !== 'pendiente'">
                <span class="code small" :style="{ color: i.status === 'rechazada' ? 'var(--wn)' : 'var(--gd)' }">{{ DONE[i.status] }}</span>
                <button v-if="canEdit" type="button" class="btn link small undo" :disabled="busy === i.id" @click="act(i, 'deshacer')">Deshacer</button>
              </template>
            </span>
          </div>
          <div v-if="open === i.id" class="rmore small"><p>{{ i.reason }}</p></div>
          <div v-if="noFor === i.id" class="rform">
            <input v-model="noText" type="text" placeholder="Motivo (opcional)" maxlength="300">
            <button type="button" class="btn small" :disabled="busy === i.id" @click="act(i, 'no', noText)">Guardar</button>
          </div>
        </div>
      </div>
      <p v-for="i in stays" :key="i.id" class="small stay"><b v-if="i.cardIn">{{ i.cardIn }} · </b><span>{{ i.short }}</span><span v-if="i.reason && i.reason !== i.short" class="muted"> — {{ i.reason }}</span></p>
    </template>
    <p v-else-if="data" class="small muted">{{ data.pending ? 'Revisión pedida · Claude la publica en las próximas horas.' : 'Claude aún no revisa esto.' }}</p>
    <button v-if="canEdit && data && !data.pending && !items.length" type="button" class="btn small" :disabled="reqBusy" @click="reqNote = `Revisar ${areaLabel ?? area}`; request()">Pedir a Claude</button>
  </div>
  <div v-else class="crev">
    <p v-if="rv && pending.length" class="code small after">Con la propuesta: {{ after }} cartas</p>
    <div class="between rhead"><span class="code muted">Revisión de Claude{{ rv ? ` · ${fmtDate(rv.createdAt)}` : '' }}</span><span v-if="pending.length" class="code muted">{{ pending.length }} por responder</span></div>
    <p v-if="data?.pending" class="small muted">Revisión pedida · Claude la publica en las próximas horas.</p>
    <p v-if="msg" class="note ok" role="status">{{ msg }}</p>
    <p v-if="err" class="note err" role="alert">{{ err }}</p>

    <template v-if="rv">
      <p class="rsum">{{ rv.summary }}</p>
      <p v-if="rv.outdated" class="small muted">El mazo cambió después de esta revisión.</p>

      <div v-for="g in groups" :key="g.key" class="rgroup">
        <span class="code muted glabel">{{ g.label }} · {{ g.rows.length }}</span>
        <div v-for="i in g.rows" :key="i.id" class="rrow" :class="{ done: i.status !== 'pendiente' }">
          <div class="rline">
            <span class="thumbs">
              <button v-if="i.kind === 'cambio'" type="button" class="th" :aria-label="`Ver ${i.cardOut}`" @click="show(i.cardOut, i.outOracle)"><img v-if="i.outOracle" :src="`/img/small/${i.outOracle}`" alt="" width="34" height="47" loading="lazy"><span v-else class="ph" /></button>
              <span v-if="i.kind === 'cambio'" class="muted arr" aria-hidden="true">→</span>
              <button type="button" class="th" :aria-label="`Ver ${main(i).name}`" @click="show(main(i).name, main(i).oracle)"><img v-if="main(i).oracle" :src="`/img/small/${main(i).oracle}`" alt="" width="34" height="47" loading="lazy"><span v-else class="ph" /></button>
            </span>
            <button type="button" class="rtext" :aria-expanded="open === i.id" @click="open = open === i.id ? null : i.id">
              <b :style="{ color: i.kind === 'sale' ? 'var(--rd)' : 'var(--ink)' }">{{ i.kind === 'sale' ? '− ' : i.kind === 'entra' ? '+ ' : '' }}{{ main(i).name }}</b>
              <span class="small muted">{{ sub(i) }}</span>
              <span class="code small why">{{ open === i.id ? 'Ocultar ▴' : 'Por qué ▾' }}</span>
            </button>
            <span class="rbtn">
              <template v-if="i.status === 'pendiente' && canEdit">
                <button type="button" class="ib ok" :disabled="busy === i.id" :aria-label="i.src === 'compra' ? `Comprar ${main(i).name}` : 'Aplicar'" :title="i.src === 'compra' ? 'A Compras' : 'Aplicar'" @click="act(i, 'aplicar')">{{ i.src === 'compra' ? '🛒' : '✓' }}</button>
                <button type="button" class="ib" :disabled="busy === i.id" aria-label="No" title="No" @click="noFor = noFor === i.id ? null : i.id">✕</button>
              </template>
              <template v-else-if="i.status !== 'pendiente'">
                <span class="code small" :style="{ color: i.status === 'rechazada' ? 'var(--wn)' : 'var(--gd)' }">{{ DONE[i.status] }}</span>
                <button v-if="canEdit" type="button" class="btn link small undo" :disabled="busy === i.id" @click="act(i, 'deshacer')">Deshacer</button>
              </template>
            </span>
          </div>
          <div v-if="open === i.id" class="rmore small">
            <p>{{ i.reason }}</p>
            <p v-if="i.answer" class="muted">Respuesta: {{ i.answer }}</p>
          </div>
          <div v-if="noFor === i.id" class="rform">
            <input v-model="noText" type="text" placeholder="Motivo (opcional)" maxlength="300">
            <button type="button" class="btn small" :disabled="busy === i.id" @click="act(i, 'no', noText)">Guardar</button>
          </div>
        </div>
      </div>

      <div v-if="stays.length" class="rgroup">
        <span class="code muted glabel">Se quedan</span>
        <p v-for="i in stays" :key="i.id" class="small stay">
          <button v-if="i.cardIn" type="button" class="nameb" @click="show(i.cardIn, i.inOracle)">{{ i.cardIn }}</button>
          <span class="muted"> · {{ i.short || i.reason }}</span>
        </p>
      </div>

      <div v-for="(q, k) in rv.questions.filter((x: any) => x.options?.length)" :key="k" class="rq">
        <p class="small">{{ q.q }}</p>
        <span class="chips"><button v-for="o in q.options" :key="o" type="button" class="chipb" :class="{ on: rv.answers[rv.questions.indexOf(q)] === o }" :disabled="!canEdit" @click="answer(rv.questions.indexOf(q), o)">{{ o }}</button></span>
      </div>
    </template>
    <p v-else-if="data" class="small muted">Aún sin revisión de Claude.</p>

    <div v-if="canEdit" class="ractions">
      <button v-if="freePending.length" type="button" class="btn primary" :disabled="busy !== null" @click="applyFree">Aplicar las libres ({{ freePending.length }})</button>
      <button v-if="!reqOpen" type="button" class="btn" @click="reqOpen = true">Pedir revisión</button>
    </div>
    <div v-if="reqOpen" class="rform">
      <input v-model="reqNote" type="text" maxlength="300" placeholder="Qué mirar (opcional)">
      <button type="button" class="btn small primary" :disabled="reqBusy" @click="request">Pedir</button>
      <button type="button" class="btn link small" @click="reqOpen = false">Cancelar</button>
    </div>
  </div>
</template>

<style scoped>
.crev { display: flex; flex-direction: column; gap: 10px; }
.carea { gap: 4px; padding: 8px 0 12px; }
.alabel { color: var(--ac); }
.after { color: var(--gd); margin-top: -6px; }
.rhead { border-top: 1px solid var(--ln); padding-top: 12px; }
.rsum { font-size: 15px; margin: 0; }
.rgroup { display: flex; flex-direction: column; }
.glabel { padding: 6px 0 2px; font-size: 11px; }
.rrow { border-top: 1px solid var(--ln); padding: 8px 0; }
.rrow.done .rline > :not(.rbtn) { opacity: .55; }
.why { color: var(--ac); font-size: 11px; }
.undo { opacity: 1; }
.rline { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; gap: 10px; align-items: center; }
.thumbs { display: flex; align-items: center; gap: 4px; }
.th { all: unset; cursor: zoom-in; display: block; }
.th img, .th .ph { width: 34px; height: 47px; border-radius: 3px; object-fit: cover; display: block; background: var(--chg); }
.arr { font-size: 12px; }
.rtext { all: unset; cursor: pointer; display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.rtext b { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rbtn { display: flex; gap: 6px; align-items: center; }
.ib { width: 40px; height: 40px; border: 1px solid var(--ink); background: transparent; cursor: pointer; font-size: 16px; padding: 0; }
.ib.ok { background: var(--ac); color: #fff; border-color: var(--ac); }
.rmore { padding: 8px 0 0 0; display: flex; flex-direction: column; gap: 4px; }
.rmore p { margin: 0; }
.rform { display: flex; gap: 8px; flex-wrap: wrap; padding-top: 8px; }
.rform input { flex: 1 1 200px; font-size: 16px; }
.stay { margin: 4px 0; }
.nameb { all: unset; cursor: zoom-in; font-weight: 600; border-bottom: 1px dotted currentColor; }
.rq { border-top: 1px solid var(--ln); padding-top: 10px; }
.rq p { margin: 0 0 8px; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; }
.chipb { border: 1px solid var(--ink); background: transparent; padding: 7px 12px; cursor: pointer; font-size: 14px; }
.chipb.on { background: var(--ink); color: var(--bg, #fff); }
.ractions { display: flex; gap: 8px; flex-wrap: wrap; padding-top: 4px; }
</style>
