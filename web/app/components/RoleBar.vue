<script setup lang="ts">
// Barra de una función: tus cartas (relleno), rango normal (caja) y lo típico (raya).
const props = defineProps<{ r: any, max: number, color: string }>()
const pct = (v: number) => `${Math.min(100, (v / Math.max(1, props.max)) * 100)}%`
</script>

<template>
  <span class="rb" role="img" :aria-label="`${r.label}: ${r.have} en el mazo${r.rangeSources >= 2 ? `, rango ${r.lo} a ${r.hi}` : ''}${r.avg != null ? `, típico ${r.avg}` : ''}`">
    <i class="fill" :style="{ width: pct(r.have), background: color }" />
    <b v-if="r.rangeSources >= 2 && r.hi > 0" class="box" :style="{ left: pct(r.lo), width: `max(4px, ${pct(Math.max(r.hi - r.lo, 0))})` }" />
    <em v-if="r.avg" class="typ" :style="{ left: `calc(${pct(r.avg)} - 1px)` }" />
  </span>
</template>

<style scoped>
.rb { display: block; position: relative; height: 10px; background: var(--ln2); }
.fill { position: absolute; inset: 0 auto 0 0; }
.box { position: absolute; top: -4px; bottom: -4px; outline: 1px solid var(--ink); }
.typ { position: absolute; top: -6px; bottom: -6px; width: 2px; background: var(--ink); }
</style>
