<script setup lang="ts">
// Plan del mazo: cómo gana, qué pide el comandante, recursos que gasta / cuida y piezas protegidas.
// Lo usa el motor de sugerencias (job/mtgjob/plan.py). Sin guardar = propuesta automática (no cambia nada).
const props = defineProps<{ deckId: number, plan: any, canEdit: boolean }>()
const emit = defineEmits<{ saved: [] }>()
const pick = reactive({ wins: [] as string[], wants: [] as string[], spends: [] as string[], protects: [] as string[], protected: [] as string[] })
function load() {
  for (const k of ['wins', 'wants', 'spends', 'protects', 'protected'] as const) pick[k] = [...(props.plan?.[k] ?? [])]
}
watch(() => props.plan, load, { immediate: true })
const { data: names } = useApi(() => `/api/decks/${props.deckId}/names`, { default: () => ({ names: [] as string[] }), lazy: true })
const newPiece = ref('')
const msg = ref(''), err = ref(''), saving = ref(false)
function toggle(k: 'wins' | 'wants' | 'spends' | 'protects', v: string) {
  if (!props.canEdit) return
  pick[k] = pick[k].includes(v) ? pick[k].filter(x => x !== v) : [...pick[k], v]
  // Un recurso no puede gastarse y cuidarse a la vez
  if (k === 'spends' && pick.spends.includes(v)) pick.protects = pick.protects.filter(x => x !== v)
  if (k === 'protects' && pick.protects.includes(v)) pick.spends = pick.spends.filter(x => x !== v)
}
function addPiece() {
  const n = newPiece.value.trim()
  if (n && !pick.protected.includes(n)) pick.protected.push(n)
  newPiece.value = ''
}
async function save(reset = false) {
  saving.value = true; msg.value = ''; err.value = ''
  try {
    await adminCall(`/api/admin/decks/${props.deckId}`, { method: 'PATCH', body: { plan: reset ? null : { ...pick } } })
    msg.value = reset ? 'Plan borrado: vuelve la propuesta automática.' : 'Plan guardado. Las sugerencias se recalculan en unos minutos.'
    emit('saved')
  } catch (e: any) { err.value = e.message } finally { saving.value = false }
}
const BLOCKS = computed(() => [
  { k: 'wins', title: 'Cómo gana', help: 'El reloj principal. Una carta que solo empuja otro reloj queda filtrada.', opts: props.plan?.options?.wins ?? [] },
  { k: 'wants', title: 'Qué pide el comandante', help: 'Solo esto cuenta como «activa al comandante» (exacto: fichas no es atacar).', opts: props.plan?.options?.wants ?? [] },
  { k: 'spends', title: 'Recursos que el mazo gasta', help: 'Una carta que gasta esto suma (no es desventaja).', opts: props.plan?.options?.spends ?? [] },
  { k: 'protects', title: 'Recursos que cuida', help: 'Una carta que gasta esto resta.', opts: props.plan?.options?.spends ?? [] },
] as const)
</script>

<template>
  <section class="card">
    <div class="between"><h2>Plan del mazo</h2><span class="code" :style="{ color: plan?.saved ? 'var(--gd)' : 'var(--mu)' }">{{ plan?.saved ? 'Guardado · lo usan las sugerencias' : 'Propuesta automática · sin guardar' }}</span></div>
    <p class="small muted">Armado del texto del comandante y las mecánicas clave. Las sugerencias lo usan solo cuando está guardado.</p>
    <div class="pgrid">
      <div v-for="b in BLOCKS" :key="b.k" class="pblk">
        <b>{{ b.title }}</b>
        <span class="small muted">{{ b.help }}</span>
        <div class="opts">
          <button v-for="[v, l] in b.opts" :key="v" type="button" class="opt" :class="{ on: (pick as any)[b.k].includes(v) }" :aria-pressed="(pick as any)[b.k].includes(v)" :disabled="!canEdit" @click="toggle(b.k, v)">{{ l }}</button>
        </div>
      </div>
      <div class="pblk">
        <b>Piezas protegidas</b>
        <span class="small muted">Nunca se proponen para salir (además de las fijadas, las del precon y las que empujan el plan).</span>
        <div class="opts">
          <span v-for="n in pick.protected" :key="n" class="opt on">{{ n }} <button v-if="canEdit" type="button" class="x" :aria-label="`Quitar ${n}`" @click="pick.protected = pick.protected.filter(x => x !== n)">✕</button></span>
          <span v-if="!pick.protected.length" class="small muted">Ninguna</span>
        </div>
        <div v-if="canEdit" class="row add"><input v-model="newPiece" list="plan-names" placeholder="Carta del mazo" aria-label="Agregar pieza protegida" @keydown.enter.prevent="addPiece"><datalist id="plan-names"><option v-for="n in names.names" :key="n" :value="n" /></datalist><button type="button" class="btn small" @click="addPiece">Agregar</button></div>
      </div>
      <div class="pblk">
        <b>Mecánicas clave</b>
        <span class="small muted">Se eligen en el bloque «Mecánicas clave» de esta pestaña. Mandan sobre las estrategias de EDHREC.</span>
      </div>
    </div>
    <div v-if="canEdit" class="row" style="gap: 10px; margin-top: 12px; flex-wrap: wrap">
      <button type="button" class="btn primary small" :disabled="saving" @click="save()">{{ saving ? 'Guardando…' : 'Guardar plan' }}</button>
      <button v-if="plan?.saved" type="button" class="btn small" :disabled="saving" @click="save(true)">Volver a la propuesta automática</button>
      <span v-if="msg" class="small muted" role="status">{{ msg }}</span><span v-if="err" class="small" style="color: var(--rd)" role="alert">{{ err }}</span>
    </div>
  </section>
</template>

<style scoped>
.pgrid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 380px), 1fr)); gap: 0 40px; margin-top: 8px; }
.pblk { display: flex; flex-direction: column; gap: 4px; border-top: 1px solid var(--ln); padding: 12px 0; }
.opts { display: flex; gap: 6px; flex-wrap: wrap; margin-top: 4px; }
.opt { border: 1px solid var(--ink); background: none; padding: 6px 10px; font: inherit; font-size: 13px; cursor: pointer; color: var(--ink); display: inline-flex; gap: 6px; align-items: center; }
.opt.on { background: var(--ink); color: var(--bg, #EDEDE7); }
.opt:disabled { cursor: default; }
.x { all: unset; cursor: pointer; font-size: 11px; }
.add { gap: 8px; margin-top: 6px; }
.add input { min-height: 36px; border: 1px solid var(--ink); padding: 0 10px; background: var(--sf); flex: 1; min-width: 0; }
</style>
