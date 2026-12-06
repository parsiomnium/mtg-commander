<script setup lang="ts">
const props = defineProps<{ value: number | null | undefined }>()
const tone = computed(() => (props.value == null ? '' : props.value >= 10 ? 'pos' : props.value <= -5 ? 'neg' : 'neu'))
</script>

<template>
  <span class="syn" :class="tone" :title="'Sinergia con este comandante'">sinergia {{ value == null ? '—' : (value > 0 ? '+' : '') + Math.round(value) }}</span>
</template>

<style scoped>
.syn { font-size: 12px; padding: 2px 8px; border-radius: 10px; background: var(--bg); color: var(--mu); white-space: nowrap; align-self: flex-start; font-weight: 600; }
.pos { background: var(--gds); color: var(--gd); }
.neg { background: var(--wns); color: var(--rd); }
</style>
