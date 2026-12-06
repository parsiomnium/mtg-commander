<script setup lang="ts">
const props = defineProps<{ value: number | null | undefined }>()
const tone = computed(() => (props.value == null ? '' : props.value >= 10 ? 'pos' : props.value <= -5 ? 'neg' : ''))
</script>

<template>
  <span class="chip syn" :class="tone" title="Sinergia con este comandante">SIN. {{ value == null ? '—' : (value > 0 ? '+' : '') + Math.round(value) }}</span>
</template>

<style scoped>
.syn { align-self: flex-start; }
.pos { color: var(--gd); }
.neg { color: var(--rd); }
</style>
