<script setup lang="ts">
// Botón para recalcular sugerencias, recortes y plan de bracket cuando una quiera (no esperar al job diario).
const { data: me, refresh } = useMe()
const err = ref('')
const state = computed(() => me.value?.analysis ?? 'listo')
const last = computed(() => {
  const t = me.value?.lastRun?.finished_at
  return t ? new Date(t).toLocaleString('es-CL', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—'
})
async function ask() {
  err.value = ''
  if (!me.value?.user) return navigateTo({ path: '/editar', query: { volver: useRoute().fullPath } })
  try { await adminCall('/api/admin/analyze'); await refresh() } catch (e: any) { err.value = e.message }
}
// Mientras hay un pedido en curso, revisa cada 30 s y recarga los datos al terminar
let timer: any
watch(state, (s, before) => {
  clearInterval(timer)
  if (s !== 'listo') timer = setInterval(() => refresh(), 30000)
  else if (before && before !== 'listo') refreshNuxtData()
}, { immediate: true })
onBeforeUnmount(() => clearInterval(timer))
</script>

<template>
  <div class="anb">
    <button class="btn soft" type="button" :disabled="state !== 'listo'" @click="ask">
      {{ state === 'pedido' ? 'Análisis pedido…' : state === 'analizando' ? 'Analizando…' : 'Actualizar análisis' }}
    </button>
    <span class="small muted">
      <template v-if="state === 'pedido'">{{ (me as any)?.analysisImmediate ? 'Parte en menos de 1 min y tarda ~3.' : 'Parte en 10 a 20 min y tarda ~3.' }} Se puede cerrar la página.</template>
      <template v-else-if="state === 'analizando'">Tarda unos 3 minutos.</template>
      <template v-else>Último: {{ last }}</template>
    </span>
    <p v-if="err" class="note err">{{ err }}</p>
  </div>
</template>

<style scoped>
.anb { display: flex; flex-direction: column; gap: 4px; align-items: flex-start; }
</style>
