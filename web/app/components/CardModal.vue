<script setup lang="ts">
// Carta en grande con su información. Esc o clic fuera cierra; ← → pasa a la anterior o siguiente.
const props = defineProps<{ card: any | null, roleLabel?: Record<string, string>, hasPrev?: boolean, hasNext?: boolean }>()
const emit = defineEmits<{ close: [], prev: [], next: [] }>()
const dlg = ref<HTMLDialogElement | null>(null)
watch(() => props.card, (c) => {
  if (!dlg.value) return
  if (c && !dlg.value.open) dlg.value.showModal()
  if (!c && dlg.value.open) dlg.value.close()
})
function onKey(e: KeyboardEvent) {
  if (e.key === 'ArrowLeft' && props.hasPrev) { e.preventDefault(); emit('prev') }
  if (e.key === 'ArrowRight' && props.hasNext) { e.preventDefault(); emit('next') }
}
function onClick(e: MouseEvent) { if (e.target === dlg.value) emit('close') }
const img = computed(() => props.card?.img ?? (props.card?.oracleId ? `/img/large/${props.card.oracleId}` : null))
const fmtPct = (v: number | null | undefined) => v == null ? 'sin registro' : `${(Math.round(v * 10) / 10).toLocaleString('es-CL')} %`
const fmtClp = (v: number | null | undefined) => v == null ? '—' : '$' + new Intl.NumberFormat('es-CL').format(v)
const scryfall = computed(() => props.card ? `https://scryfall.com/search?q=${encodeURIComponent('!"' + props.card.name + '"')}` : '#')
</script>

<template>
  <dialog ref="dlg" class="cm" :aria-label="card?.name ?? 'Carta'" @close="emit('close')" @click="onClick" @keydown="onKey">
    <div v-if="card" class="cmin">
      <div class="cimg">
        <img v-if="img" :src="img" :alt="card.name" width="488" height="680">
        <div v-else class="gph">{{ card.name }}</div>
      </div>
      <div class="cinfo">
        <div class="between"><span class="code muted">{{ card.quantity > 1 ? `${card.quantity} copias` : '' }}</span><button type="button" class="x" aria-label="Cerrar" @click="emit('close')">✕</button></div>
        <h2>{{ card.name }}</h2>
        <p v-if="card.type" class="muted">{{ card.type }}<span v-if="card.manaCost" class="code"> · {{ card.manaCost }}</span></p>
        <p v-if="card.text" class="otext">{{ card.text }}</p>
        <div v-if="card.roles?.length || card.gameChanger" class="tags">
          <span v-for="r in card.roles" :key="r" class="chip">{{ roleLabel?.[r] ?? r }}</span>
          <span v-if="card.gameChanger" class="chip warn">Game Changer</span>
        </div>
        <table class="kv">
          <tbody>
            <tr v-if="card.inclusion !== undefined"><th>Inclusión con el comandante</th><td class="num">{{ fmtPct(card.inclusion) }}</td></tr>
            <tr v-if="card.synergy != null"><th>Sinergia</th><td><SynergyChip :value="card.synergy" show-number /></td></tr>
            <tr><th>Precio</th><td class="num">{{ fmtClp(card.clp) }}</td></tr>
          </tbody>
        </table>
        <slot />
        <div class="nav">
          <button type="button" class="btn link" :disabled="!hasPrev" @click="emit('prev')">← Anterior</button>
          <a :href="scryfall" target="_blank" rel="noopener" class="small">Ver en Scryfall ↗</a>
          <button type="button" class="btn link" :disabled="!hasNext" @click="emit('next')">Siguiente →</button>
        </div>
      </div>
    </div>
  </dialog>
</template>

<style scoped>
.cm { border: 1px solid var(--ink); background: var(--bg); color: var(--ink); padding: 0; width: min(920px, 94vw); max-height: 92vh; }
.cm::backdrop { background: rgba(20, 20, 20, .55); }
.cmin { display: grid; grid-template-columns: minmax(0, 420px) minmax(0, 1fr); gap: 24px; padding: 20px; }
.cimg img, .cimg .gph { width: 100%; height: auto; display: block; border-radius: 14px; }
.cimg .gph { aspect-ratio: 488 / 680; display: grid; place-items: center; background: var(--ln); }
.cinfo { display: flex; flex-direction: column; gap: 10px; min-width: 0; }
.cinfo h2 { margin: 0; }
.otext { white-space: pre-line; margin: 0; font-size: 15px; line-height: 1.45; border-left: 3px solid var(--ln); padding-left: 10px; }
.tags { display: flex; gap: 6px; flex-wrap: wrap; }
.kv th { text-align: left; font-weight: 400; color: var(--mu); padding: 6px 12px 6px 0; }
.kv td { padding: 6px 0; }
.x { border: 1px solid var(--ink); background: transparent; width: 36px; height: 36px; cursor: pointer; font-size: 16px; }
.nav { display: flex; justify-content: space-between; align-items: center; margin-top: auto; padding-top: 10px; border-top: 1px solid var(--ln); }
@media (max-width: 700px) {
  .cmin { grid-template-columns: 1fr; padding: 14px; gap: 14px; }
  .cimg { max-width: 330px; margin: 0 auto; width: 100%; }
}
</style>
