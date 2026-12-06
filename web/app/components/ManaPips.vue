<script setup lang="ts">
const props = defineProps<{ identity: string, size?: number }>()
const NAMES: Record<string, string> = { W: 'blanco', U: 'azul', B: 'negro', R: 'rojo', G: 'verde' }
const pips = computed(() => 'WUBRG'.split('').filter(c => props.identity?.includes(c)))
const label = computed(() => pips.value.length ? 'Colores: ' + pips.value.map(c => NAMES[c]).join(', ') : 'Incoloro')
</script>

<template>
  <span class="pips" role="img" :aria-label="label">
    <span v-for="c in pips" :key="c" class="pip" :class="c" :style="{ width: (size ?? 20) + 'px', height: (size ?? 20) + 'px' }">{{ c }}</span>
    <span v-if="!pips.length" class="pip C" :style="{ width: (size ?? 20) + 'px', height: (size ?? 20) + 'px' }">C</span>
  </span>
</template>

<style scoped>
.pips { display: inline-flex; gap: 3px; flex: none; }
.pip { border-radius: 50%; display: grid; place-items: center; font-size: 10px; font-weight: 700; color: #fff; }
.W { background: var(--mana-W); color: var(--mana-W-ink); }
.U { background: var(--mana-U); }
.B { background: var(--mana-B); }
.R { background: var(--mana-R); }
.G { background: var(--mana-G); }
.C { background: #9A9893; }
</style>
