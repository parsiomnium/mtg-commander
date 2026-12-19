<script setup lang="ts">
// Revisión de Claude: recomendaciones de cambios escritas por Claude (no por fórmulas), con su porqué.
// Cada punto se aplica, se rechaza con motivo o se comenta; Claude lee las respuestas en la próxima revisión.
const props = defineProps<{ deckId: number, canEdit: boolean }>()
const emit = defineEmits<{ changed: [] }>()
const { data, refresh } = await useFetch<any>(() => `/api/decks/${props.deckId}/review`, { server: false, lazy: true })
const cardView = useCardView()
const busy = ref<number | null>(null), msg = ref(''), err = ref('')
const noFor = ref<number | null>(null), noText = ref(''), comFor = ref<number | null>(null), comText = ref('')
const reqOpen = ref(false), reqNote = ref(''), reqBusy = ref(false)
const KIND: Record<string, string> = { cambio: 'Cambio', sale: 'Sale', entra: 'Entra', nota: 'Nota' }
const STATUS: Record<string, string> = { aplicada: '✓ Aplicada', rechazada: '✕ No', en_compras: '→ En Compras' }
const SRC = (s: string | null) => !s ? '' : s === 'libre' ? 'Libre en la colección' : s === 'compra' ? 'Hay que comprarla' : s === 'basica' ? 'Básica' : s.startsWith('mazo:') ? 'Viene de otro mazo' : s
const pendingCount = computed(() => (data.value?.latest?.items ?? []).filter((i: any) => i.status === 'pendiente' && i.kind !== 'nota').length)
const list = (r: any) => r.items.flatMap((i: any) => [i.cardIn && { name: i.cardIn, oracleId: i.inOracle }, i.cardOut && { name: i.cardOut, oracleId: i.outOracle }]).filter(Boolean)

async function act(i: any, action: string, text?: string) {
  busy.value = i.id; msg.value = ''; err.value = ''
  try {
    const r: any = await adminCall(`/api/admin/reviews/${i.id}`, { body: { action, text } })
    if (r.reminder) msg.value = r.reminder
    noFor.value = null; comFor.value = null; noText.value = ''; comText.value = ''
    await refresh()
    if (action === 'aplicar') emit('changed')
  } catch (e: any) { err.value = e?.message || 'No se pudo guardar' }
  busy.value = null
}
async function request() {
  reqBusy.value = true; err.value = ''
  try {
    await adminCall(`/api/admin/decks/${props.deckId}/review-request`, { body: { note: reqNote.value || undefined } })
    reqOpen.value = false; reqNote.value = ''; await refresh()
  } catch (e: any) { err.value = e?.message || 'No se pudo pedir la revisión' }
  reqBusy.value = false
}
</script>

<template>
  <section id="revision" class="card wide crev">
    <div class="between" style="align-items: baseline; gap: 12px; flex-wrap: wrap">
      <h2>Revisión de Claude</h2>
      <span v-if="data?.latest" class="code muted">{{ fmtDate(data.latest.createdAt) }}{{ pendingCount ? ` · ${pendingCount} por responder` : '' }}</span>
    </div>
    <p class="small muted">Recomendaciones escritas por Claude leyendo el mazo, su estrategia, el historial, las partidas y tus respuestas anteriores. Lo que digas «No» no se vuelve a proponer sin un motivo nuevo.</p>
    <p v-if="data?.pending" class="note">Revisión pedida el {{ fmtDate(data.pending.createdAt) }}. Claude la publica aquí en las próximas horas.</p>
    <p v-if="msg" class="note ok" role="status">{{ msg }}</p>
    <p v-if="err" class="note err" role="alert">{{ err }}</p>

    <template v-if="data?.latest">
      <p v-if="data.latest.outdated" class="note warn">El mazo cambió después de esta revisión: algunos puntos pueden ya no aplicar.</p>
      <p class="rsum">{{ data.latest.summary }}</p>
      <div v-if="data.latest.questions.length" class="rq">
        <b class="code">Preguntas de Claude</b>
        <p v-for="(q, k) in data.latest.questions" :key="k" class="small">{{ q }}</p>
        <p class="small muted">Contesta en el comentario de un punto o en el chat con Claude.</p>
      </div>
      <article v-for="i in data.latest.items" :key="i.id" class="ritem" :class="{ done: i.status !== 'pendiente' }">
        <div class="rcards">
          <span class="code rkind">{{ KIND[i.kind] }}</span>
          <button v-if="i.cardIn" type="button" class="rc" @click="cardView.open({ name: i.cardIn, oracleId: i.inOracle }, list(data.latest))">
            <img v-if="i.inOracle" :src="`/img/small/${i.inOracle}`" alt="" width="44" height="61" loading="lazy"><span v-else class="ph" />
            <span><b style="color: var(--gd)">+ {{ i.cardIn }}</b><span class="small muted">{{ SRC(i.src) }}{{ i.src === 'compra' && i.clp ? ` · ${fmtClp(i.clp)}` : '' }}</span></span>
          </button>
          <button v-if="i.cardOut" type="button" class="rc" @click="cardView.open({ name: i.cardOut, oracleId: i.outOracle }, list(data.latest))">
            <img v-if="i.outOracle" :src="`/img/small/${i.outOracle}`" alt="" width="44" height="61" loading="lazy"><span v-else class="ph" />
            <span><b style="color: var(--rd)">− {{ i.cardOut }}</b></span>
          </button>
        </div>
        <p class="small">{{ i.reason }}</p>
        <p v-if="i.answer" class="small muted">Tu respuesta: {{ i.answer }}</p>
        <div class="ract">
          <span v-if="i.status !== 'pendiente'" class="code" :style="{ color: i.status === 'rechazada' ? 'var(--wn)' : 'var(--gd)' }">{{ STATUS[i.status] }}</span>
          <template v-if="canEdit">
            <template v-if="i.status === 'pendiente' && i.kind !== 'nota'">
              <button type="button" class="btn small primary" :disabled="busy === i.id" @click="act(i, 'aplicar')">{{ i.src === 'compra' ? 'A Compras' : 'Aplicar' }}</button>
              <button type="button" class="btn small" :disabled="busy === i.id" @click="noFor = noFor === i.id ? null : i.id">No</button>
            </template>
            <button v-if="i.status === 'rechazada'" type="button" class="btn link small" :disabled="busy === i.id" @click="act(i, 'deshacer')">Deshacer</button>
            <button type="button" class="btn link small" @click="comFor = comFor === i.id ? null : i.id; comText = i.answer ?? ''">Comentar</button>
          </template>
        </div>
        <div v-if="noFor === i.id" class="rform">
          <input v-model="noText" type="text" placeholder="¿Por qué no? (opcional, ayuda a la próxima revisión)" maxlength="500">
          <button type="button" class="btn small" :disabled="busy === i.id" @click="act(i, 'no', noText)">Guardar «No»</button>
        </div>
        <div v-if="comFor === i.id" class="rform">
          <input v-model="comText" type="text" placeholder="Comentario para Claude" maxlength="500">
          <button type="button" class="btn small" :disabled="busy === i.id || !comText.trim()" @click="act(i, 'comentar', comText)">Guardar</button>
        </div>
      </article>
    </template>
    <p v-else-if="data" class="small muted">Este mazo aún no tiene revisión de Claude.</p>

    <div v-if="canEdit" class="rreq">
      <button v-if="!reqOpen" type="button" class="btn" @click="reqOpen = true">{{ data?.pending ? 'Agregar nota al pedido' : 'Pedir revisión a Claude' }}</button>
      <template v-else>
        <textarea v-model="reqNote" rows="2" maxlength="500" placeholder="Qué quieres que mire (opcional): «me falta robo», «quiero meter X»…" />
        <span class="row" style="gap: 8px"><button type="button" class="btn primary" :disabled="reqBusy" @click="request">Pedir</button><button type="button" class="btn link" @click="reqOpen = false">Cancelar</button></span>
      </template>
      <span class="small muted">También se puede pedir en el chat: «revisa {mazo}».</span>
    </div>

    <details v-if="data?.older?.length" class="rold">
      <summary class="code">Revisiones anteriores · {{ data.older.length }}</summary>
      <div v-for="r in data.older" :key="r.id" class="stack" style="padding: 8px 0">
        <b class="code muted">{{ fmtDate(r.createdAt) }}</b>
        <p class="small">{{ r.summary }}</p>
        <p v-for="i in r.items" :key="i.id" class="small">{{ KIND[i.kind] }}: {{ [i.cardIn && `+ ${i.cardIn}`, i.cardOut && `− ${i.cardOut}`].filter(Boolean).join(' · ') }} — <span class="muted">{{ STATUS[i.status] ?? 'sin responder' }}{{ i.answer ? ` · ${i.answer}` : '' }}</span></p>
      </div>
    </details>
  </section>
</template>

<style scoped>
.crev { border-top: 4px solid var(--d-accent, var(--ac)); }
.rsum { font-size: 16px; line-height: 1.5; white-space: pre-wrap; }
.rq { border-left: 3px solid var(--ac); padding: 4px 0 4px 12px; display: flex; flex-direction: column; gap: 4px; }
.ritem { border-top: 1px solid var(--ln); padding: 12px 0; display: flex; flex-direction: column; gap: 8px; }
.ritem.done { opacity: .6; }
.rcards { display: flex; flex-wrap: wrap; gap: 10px 18px; align-items: center; }
.rkind { min-width: 54px; color: var(--mu); }
.rc { all: unset; cursor: zoom-in; display: flex; gap: 10px; align-items: center; }
.rc img, .rc .ph { width: 44px; height: 61px; border-radius: 3px; object-fit: cover; background: var(--chg); display: block; }
.rc > span { display: flex; flex-direction: column; }
.ract { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.rform { display: flex; gap: 8px; flex-wrap: wrap; }
.rform input { flex: 1 1 220px; font-size: 16px; }
.rreq { display: flex; flex-direction: column; gap: 8px; align-items: flex-start; border-top: 1px solid var(--ln); padding-top: 12px; }
.rreq textarea { width: 100%; font-size: 16px; font-family: var(--font); }
.rold summary { cursor: pointer; padding: 8px 0; }
</style>
