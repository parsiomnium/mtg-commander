<script setup lang="ts">
// Barra de porcentaje con color según el valor: verde alto, naranjo medio, gris bajo.
const props = defineProps<{ value: number | null | undefined, label?: string }>()
const v = computed(() => Math.max(0, Math.min(100, props.value ?? 0)))
const color = computed(() => (v.value >= 40 ? 'var(--gd)' : v.value >= 15 ? 'var(--wn)' : 'var(--mu)'))
</script>

<template>
  <span class="pct" :title="label">
    <span class="track"><i :style="{ width: v + '%', background: color }" /></span>
    <span class="num small" :style="{ color }">{{ value == null ? '—' : `${Math.round(value)} %` }}</span>
  </span>
</template>

<style scoped>
.pct { display: grid; grid-template-columns: minmax(0, 1fr) 44px; gap: 8px; align-items: center; }
.track { height: 8px; border-radius: 4px; background: var(--bg); overflow: hidden; }
.track i { display: block; height: 100%; border-radius: 4px; }
.num { text-align: right; font-weight: 600; }
</style>
