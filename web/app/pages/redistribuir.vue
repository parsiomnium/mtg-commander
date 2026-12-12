<script setup lang="ts">
// Redistribuir: cada carta disponible (copia libre o en un mazo que puede cederla) con su mejor destino
// entre los mazos prioridad y proyecto. Se aplica con un toque (move-in).
useHead({ title: 'Redistribuir' })
const { data: me } = useMe()
const canEdit = computed(() => !!me.value?.admin && (!me.value?.viewing || me.value.viewing.id === me.value.user?.id))
const { data, refresh } = await useApi('/api/redistribucion', { default: () => ({ items: [] as any[], computedAt: null as string | null }) })
const toF = ref(''), fromF = ref('')
const done = ref<string[]>([])
const short = (n: string | null) => (n ? n.split(',')[0] : 'Copia libre')
const tos = computed(() => [...new Set(data.value.items.map((i: any) => i.to))])
const froms = computed(() => [...new Set(data.value.items.map((i: any) => i.from ?? ''))])
const shown = computed(() => data.value.items.filter((i: any) => !done.value.includes(i.card)
  && (!toF.value || i.to === toF.value) && (fromF.value === '' || (fromF.value === '__libre' ? !i.from : i.from === fromF.value))))
const busy = ref(''), msg = ref(''), err = ref('')
// Qué sale: la propuesta (repartida para no repetir) o cualquiera de las otras 4
const outSel = ref<Record<string, string>>({})
const outOf = (i: any) => outSel.value[i.card] ?? i.out
const netOf = (i: any) => (i.outs ?? []).find((o: any) => o.name === outOf(i))?.net ?? i.net
async function apply(i: any) {
  busy.value = i.card; msg.value = ''; err.value = ''
  try {
    const r = await adminCall<any>(`/api/admin/decks/${i.to_id}/move-in`, { body: { card: i.card, fromDeckId: i.from_id, out: outOf(i) } })
    done.value = [...done.value, i.card]
    msg.value = `${r.done.join(' · ')}. Haz el mismo cambio con las cartas físicas.`
  } catch (e: any) { err.value = e.message } finally { busy.value = '' }
}
</script>

<template>
  <div class="stack page">
    <NuxtLink to="/sugerencias" class="code">← Sugerencias</NuxtLink>
    <h1>Redistribuir</h1>
    <p class="muted">Cada carta que se puede mover, con el mazo donde más rinde (entre los de rol Prioridad y Proyecto). «Ganancia neta» = lo que gana el que la recibe menos lo que pierde el que la cede. Los donantes casi no se defienden.</p>
    <p v-if="data.computedAt" class="small muted">Calculado: {{ fmtDate(data.computedAt) }}. Se recalcula en cada análisis.</p>
    <div class="row filters" style="gap: 10px; flex-wrap: wrap">
      <label class="small">Hacia <select v-model="toF"><option value="">Todos</option><option v-for="t in tos" :key="t" :value="t">{{ short(t) }}</option></select></label>
      <label class="small">Desde <select v-model="fromF"><option value="">Todos</option><option value="__libre">Copias libres</option><option v-for="f in froms.filter(Boolean)" :key="f" :value="f">{{ short(f) }}</option></select></label>
      <span class="small muted">{{ shown.length }} cartas</span>
    </div>
    <p v-if="msg" class="note ok" role="status">{{ msg }}</p>
    <p v-if="err" class="note err" role="alert">{{ err }}</p>
    <p v-if="!data.items.length" class="muted">Aún no hay cálculo. Aparece después del próximo análisis.</p>
    <div class="list">
      <CardTile v-for="i in shown" :key="i.card" :name="i.card" :oracle-id="i.oracleId" :type="i.type" :list="shown.map((x: any) => ({ name: x.card, oracleId: x.oracleId }))">
        <div class="move">
          <span class="code small">{{ short(i.from) }}</span><span aria-hidden="true">→</span><b class="code small to">{{ short(i.to) }}</b>
          <span class="num gain">+{{ netOf(i).toLocaleString('es-CL') }}</span>
        </div>
        <span class="small">{{ i.kind }}<template v-if="i.roles?.length"> · {{ i.roles.join(', ') }}</template></span>
        <label v-if="i.outs?.length" class="small outsel">Sale de {{ short(i.to) }}
          <select :value="outOf(i)" @change="outSel[i.card] = ($event.target as HTMLSelectElement).value">
            <option v-for="o in i.outs" :key="o.name" :value="o.name">{{ o.name }} (+{{ o.net.toLocaleString('es-CL') }})</option>
          </select>
        </label>
        <span v-if="i.repeat" class="small muted">Las opciones para sacar ya las usan otras cartas de esta lista: elige una igual.</span>
        <span v-for="w in i.why" :key="w" class="small muted">{{ w }}</span>
        <div v-if="canEdit" class="row" style="gap: 8px">
          <button type="button" class="obtn" :disabled="busy === i.card" @click="apply(i)">{{ busy === i.card ? 'Moviendo…' : 'Aplicar' }}</button>
          <NuxtLink :to="`/mazos/${i.to_id}`" class="small">Ver mazo</NuxtLink>
        </div>
      </CardTile>
    </div>
  </div>
</template>

<style scoped>
.page { max-width: 900px; margin: 0 auto; }
.filters select { min-height: 38px; }
.move { display: flex; gap: 8px; align-items: baseline; flex-wrap: wrap; }
.to { color: var(--ac); }
.gain { margin-left: auto; font-weight: 700; color: var(--gd); }
.outsel { display: flex; flex-direction: column; gap: 4px; max-width: 420px; }
.outsel select { min-height: 38px; }
.obtn { font: 700 12px/1 var(--code); border: 1px solid var(--ink); background: transparent; color: var(--ink); padding: 8px 12px; min-height: 36px; cursor: pointer; }
.obtn:hover { background: var(--ink); color: var(--bg); }
</style>
