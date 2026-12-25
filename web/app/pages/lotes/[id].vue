<script setup lang="ts">
// Revisar un lote leído desde fotos: lo dudoso primero; nada entra a la colección hasta «Agregar».
const route = useRoute()
const id = computed(() => Number(route.params.id))
const { data, refresh } = await useFetch(() => `/api/lotes/${id.value}`, { key: `lote-${id.value}` })
useHead({ title: () => data.value?.batch.label ?? 'Lote' })

const err = ref(''), msg = ref(''), busy = ref(false)
const active = computed(() => (data.value?.items ?? []).filter((i: any) => !i.removed))
const counts = computed(() => ({
  ok: active.value.filter((i: any) => i.status === 'ok').length,
  duda: active.value.filter((i: any) => i.status === 'duda').length,
  no: active.value.filter((i: any) => i.status === 'no').length,
  copies: active.value.filter((i: any) => i.status === 'ok').reduce((a: number, i: any) => a + i.quantity, 0),
}))
const filter = ref<'revisar' | 'todas' | 'quitadas'>('revisar')
const shown = computed(() => {
  const items = data.value?.items ?? []
  const list = filter.value === 'quitadas' ? items.filter((i: any) => i.removed)
    : filter.value === 'revisar' ? items.filter((i: any) => !i.removed && i.status !== 'ok')
      : items.filter((i: any) => !i.removed)
  // siempre de la más cara a la más barata (sin precio al final)
  return [...list].sort((a: any, b: any) => (b.clp ?? -1) - (a.clp ?? -1) || a.pos - b.pos)
})
watchEffect(() => { if (data.value && filter.value === 'revisar' && counts.value.duda + counts.value.no === 0) filter.value = 'todas' })
const editable = computed(() => data.value?.canEdit && data.value.batch.status === 'pendiente')

async function call(body: any, ok = '') {
  err.value = ''; msg.value = ''; busy.value = true
  try { const r = await adminCall(`/api/admin/lotes/${id.value}`, { body }); await refresh(); msg.value = ok; return r } catch (e: any) { err.value = e.message } finally { busy.value = false }
}
const typed = reactive<Record<number, string>>({})
const pick = (item: any, name: string) => call({ action: 'item', itemId: item.id, name })
const setQty = (item: any, q: number) => call({ action: 'item', itemId: item.id, quantity: Math.max(0, q) })
const remove = (item: any, removed = true) => call({ action: 'item', itemId: item.id, removed })
async function addAll() {
  const r: any = await call({ action: 'agregar' })
  if (r?.ok) msg.value = `Listo: ${r.added} copias libres agregadas. ${r.analysis?.immediate ? 'El análisis ya partió: en unos minutos aparecen en las sugerencias.' : 'Aparecen en las sugerencias con el próximo análisis.'}`
}
const undo = () => call({ action: 'deshacer' }, 'Lote deshecho: se restaron esas copias de la colección.')
const discard = () => call({ action: 'descartar' }, 'Lote descartado.')
const STATUS: Record<string, [string, string]> = { ok: ['✓ Segura', 'good'], duda: ['? Revisar', 'warnc'], no: ['✕ Sin leer', 'bad'] }
const BSTATUS: Record<string, string> = { pendiente: 'Pendiente de revisar', agregado: 'Agregado a la colección', deshecho: 'Deshecho', descartado: 'Descartado' }
const confirmUndo = ref(false)
</script>

<template>
  <main v-if="data" class="wrap">
    <NuxtLink to="/coleccion" class="code">← Colección</NuxtLink>
    <div class="head">
      <h1>{{ data.batch.label }} · {{ active.length }} cartas</h1>
      <span class="code" :class="{ muted: data.batch.status !== 'pendiente' }">{{ BSTATUS[data.batch.status] }}</span>
    </div>
    <p class="muted">{{ data.batch.photos ? `${data.batch.photos} fotos · ` : '' }}Cartas leídas de las fotos. Revisar solo lo amarillo y lo rojo; lo verde está seguro.</p>

    <div class="sum">
      <span class="chip good">{{ counts.ok }} seguras</span>
      <span class="chip warnc">{{ counts.duda }} por revisar</span>
      <span class="chip bad">{{ counts.no }} sin leer</span>
      <span class="seg" role="radiogroup" aria-label="Mostrar">
        <button type="button" role="radio" :aria-checked="filter === 'revisar'" :class="{ on: filter === 'revisar' }" @click="filter = 'revisar'">Por revisar</button>
        <button type="button" role="radio" :aria-checked="filter === 'todas'" :class="{ on: filter === 'todas' }" @click="filter = 'todas'">Todas</button>
        <button type="button" role="radio" :aria-checked="filter === 'quitadas'" :class="{ on: filter === 'quitadas' }" @click="filter = 'quitadas'">Quitadas</button>
      </span>
    </div>
    <p v-if="err" class="note err" role="alert">{{ err }}</p>
    <p v-if="msg" class="note ok" role="status">{{ msg }}</p>

    <div class="card"><div class="scroll"><table>
      <thead><tr><th>Estado</th><th>Carta</th><th>Cantidad</th><th class="r">Precio</th><th class="hide-sm">Ya en la colección</th><th /></tr></thead>
      <tbody>
        <tr v-for="i in shown" :key="i.id">
          <td><span class="chip" :class="STATUS[i.status][1]">{{ STATUS[i.status][0] }}</span><br><span class="small muted">foto {{ i.photo ?? '—' }}</span></td>
          <td>
            <b><CardLink v-if="i.name" :name="i.name" /><template v-else>{{ i.raw ?? 'Sin nombre' }}</template></b>
            <span v-if="i.raw && i.name && i.raw !== i.name" class="small muted"> · leí «{{ i.raw }}»</span>
            <br v-if="i.note"><span v-if="i.note" class="small">{{ i.note }}</span>
            <div v-if="editable && i.status !== 'ok'" class="fix">
              <button v-for="o in i.options" :key="o" type="button" class="obtn" @click="pick(i, o)">{{ o }}</button>
              <button v-if="i.name && i.status === 'duda' && !i.options.includes(i.name)" type="button" class="obtn" @click="pick(i, i.name)">Sí, es {{ i.name }}</button>
              <form class="row" @submit.prevent="typed[i.id] && pick(i, typed[i.id]!)">
                <input v-model="typed[i.id]" placeholder="Escribe el nombre" :aria-label="`Nombre correcto para la carta de la foto ${i.photo ?? ''}`">
                <button class="btn small" type="submit" :disabled="busy">Usar</button>
              </form>
            </div>
          </td>
          <td>
            <span v-if="editable && i.name" class="stepper" role="group" :aria-label="`Cantidad de ${i.name}`">
              <button type="button" class="obtn" :disabled="busy || i.quantity <= 1" :aria-label="`Una menos de ${i.name}`" @click="setQty(i, i.quantity - 1)">−</button>
              <b class="num">{{ i.quantity }}</b>
              <button type="button" class="obtn" :disabled="busy" :aria-label="`Una más de ${i.name}`" @click="setQty(i, i.quantity + 1)">+</button>
            </span>
            <b v-else class="num">{{ i.name ? i.quantity : '—' }}</b>
          </td>
          <td class="r"><template v-if="i.clp != null"><b>{{ fmtClp(i.clp) }}</b><template v-if="i.quantity > 1"><br><span class="small muted">{{ fmtClp(i.clp * i.quantity) }} en total</span></template></template><template v-else>—</template></td>
          <td class="small muted hide-sm">{{ [i.haveFree ? `${i.haveFree} libre${i.haveFree > 1 ? 's' : ''}` : '', i.decks.length ? 'en ' + i.decks.map((d: string) => d.split(',')[0]).join(', ') : ''].filter(Boolean).join(' · ') || 'nueva' }}</td>
          <td class="r">
            <template v-if="editable">
              <button v-if="!i.removed" type="button" class="btn link small" @click="remove(i)">Quitar</button>
              <button v-else type="button" class="btn link small" @click="remove(i, false)">Volver a poner</button>
            </template>
          </td>
        </tr>
      </tbody>
    </table></div></div>
    <p v-if="!shown.length" class="small muted">Nada en este grupo.</p>

    <div v-if="editable" class="apply">
      <span>Se agregan <b>{{ counts.copies }} copias libres</b> a la colección<template v-if="data.totalClp != null"> (valor {{ fmtClp(data.totalClp) }})</template>. Queda en el historial como «{{ data.batch.label }}».</span>
      <span class="row">
        <button class="btn" type="button" :disabled="busy" @click="discard">Descartar lote</button>
        <button class="btn primary" type="button" :disabled="busy || counts.duda + counts.no > 0" @click="addAll">{{ counts.duda + counts.no > 0 ? `Revisa ${counts.duda + counts.no} primero` : `Agregar ${counts.copies} a la colección` }}</button>
      </span>
    </div>
    <div v-else-if="data.canEdit && data.batch.status === 'agregado'" class="apply">
      <span class="small muted">Agregado el {{ new Date(data.batch.appliedAt).toLocaleString('es-CL') }}.<template v-if="data.totalClp != null"> Valor del lote: {{ fmtClp(data.totalClp) }}.</template></span>
      <span v-if="confirmUndo" class="row"><span class="small">¿Restar estas {{ counts.copies }} copias de la colección?</span><button class="btn" type="button" :disabled="busy" @click="undo">Sí, deshacer</button><button class="btn link" type="button" @click="confirmUndo = false">No</button></span>
      <button v-else class="btn" type="button" @click="confirmUndo = true">Deshacer lote</button>
    </div>
  </main>
</template>

<style scoped>
.head { display: flex; justify-content: space-between; align-items: baseline; gap: 16px; flex-wrap: wrap; margin-top: 10px; }
.sum { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin: 14px 0; }
.sum .seg { margin-left: auto; }
.good { color: var(--gd); } .warnc { color: #B07800; } .bad { color: var(--wn); }
.fix { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 8px; align-items: center; }
.fix input { min-height: 34px; width: 210px; }
.obtn { font: 700 12px/1 var(--code); border: 1px solid var(--ink); background: transparent; color: var(--ink); min-width: 30px; min-height: 30px; padding: 4px 8px; cursor: pointer; }
.obtn:disabled { opacity: .35; }
.stepper { display: inline-flex; align-items: center; gap: 8px; }
.num { min-width: 2ch; text-align: center; }
.apply { position: sticky; bottom: 0; background: var(--bg); border-top: 1px solid var(--ink); padding: 14px 0; margin-top: 16px; display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
</style>
