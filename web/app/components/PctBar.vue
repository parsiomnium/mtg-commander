<script setup lang="ts">
// Porcentaje como barra de bloques, estilo ficha técnica.
const props = defineProps<{ value: number | null | undefined, label?: string }>()
const v = computed(() => Math.max(0, Math.min(100, props.value ?? 0)))
const on = computed(() => Math.round(v.value / 10))
</script>

<template>
  <span class="pct" :title="label">
    <span class="blocks" aria-hidden="true"><i v-for="k in 10" :key="k" :class="{ on: k <= on }" /></span>
    <span class="num small">{{ value == null ? '—' : `${Math.round(value)}%` }}</span>
  </span>
</template>

<style scoped>
.pct { display: inline-grid; grid-template-columns: 80px 40px; gap: 8px; align-items: center; }
.blocks { display: grid; grid-template-columns: repeat(10, 1fr); gap: 1px; height: 10px; }
.blocks i { background: var(--ln); }
.blocks i.on { background: var(--ink); }
.num { text-align: right; }
</style>
