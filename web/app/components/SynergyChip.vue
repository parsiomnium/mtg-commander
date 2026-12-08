<script setup lang="ts">
// Sinergia con el comandante (EDHREC) en 3 niveles: Alta (+10 o más), Media (+3 a +9), Baja (+2 o menos).
const props = defineProps<{ value: number | null | undefined, showNumber?: boolean }>()
const level = computed(() => synergyLevel(props.value))
const LABEL = ['—', 'Baja', 'Media', 'Alta']
</script>

<template>
  <span class="syn" :class="`l${level}`" :title="value == null ? 'Sin dato de sinergia' : `Sinergia ${value > 0 ? '+' : ''}${Math.round(value)} (EDHREC)`">
    <i v-for="k in 3" :key="k" :class="{ on: k <= level }" />
    <span class="code lab">{{ LABEL[level] }}<template v-if="showNumber && value != null"> {{ value > 0 ? '+' : '' }}{{ Math.round(value) }}</template></span>
  </span>
</template>

<style scoped>
.syn { display: inline-flex; align-items: center; gap: 2px; white-space: nowrap; }
.syn i { width: 9px; height: 9px; background: var(--ln2); }
.lab { font-size: 11px; margin-left: 5px; }
.l3 i.on { background: var(--gd); }
.l3 .lab { color: var(--gd); }
.l2 i.on { background: var(--ink); }
.l1 i.on { background: #9A9893; }
.l1 .lab, .l0 .lab { color: var(--mu); }
</style>
