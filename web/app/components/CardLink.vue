<script setup lang="ts">
// Nombre de carta que abre su ficha. `card` puede traer oracleId/texto; `list` permite pasar a la anterior/siguiente.
const props = defineProps<{ name: string, card?: Record<string, any>, list?: (string | Record<string, any>)[] }>()
const { open } = useCardView()
</script>

<template>
  <button type="button" class="clink" :aria-label="`Ver ficha de ${name}`" @click.stop.prevent="open(card ?? name, list ?? [])"><slot>{{ name }}</slot></button>
</template>

<style scoped>
.clink { all: unset; cursor: zoom-in; text-decoration: underline dotted; text-underline-offset: 3px; font: inherit; color: inherit; }
.clink:focus-visible { outline: 2px solid var(--ac); }
</style>
