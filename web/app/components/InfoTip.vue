<script setup lang="ts">
// Botón ⓘ: muestra una explicación corta al tocarlo (el texto largo queda fuera de la vista).
defineProps<{ label?: string }>()
const open = ref(false)
</script>

<template>
  <span class="itip">
    <button type="button" class="ib" :aria-expanded="open" :aria-label="label ?? 'Más información'" @click.stop="open = !open">i</button>
    <span v-if="open" class="pop small" role="note"><slot /><button type="button" class="x" aria-label="Cerrar" @click.stop="open = false">×</button></span>
  </span>
</template>

<style scoped>
.itip { position: relative; display: inline-flex; vertical-align: middle; }
.ib { width: 20px; height: 20px; border-radius: 50%; border: 1px solid var(--ink); background: transparent; font: 700 11px var(--font); cursor: pointer; display: grid; place-items: center; padding: 0; color: var(--ink); }
.ib:hover, .ib[aria-expanded="true"] { background: var(--ink); color: var(--bg); }
.pop { position: absolute; right: 0; top: 26px; z-index: 20; width: min(320px, 80vw); background: var(--sf); border: 1px solid var(--ink); padding: 10px 28px 10px 12px; text-align: left; font-family: var(--font); text-transform: none; letter-spacing: 0; font-weight: 400; color: var(--ink); line-height: 1.45; }
.x { position: absolute; right: 4px; top: 2px; border: 0; background: none; font-size: 18px; cursor: pointer; color: var(--mu); }
</style>
