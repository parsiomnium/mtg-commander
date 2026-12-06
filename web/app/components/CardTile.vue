<script setup lang="ts">
// Carta con imagen (desde la caché de la web), nombre, datos en el slot y su texto a pedido.
const props = defineProps<{ name: string, oracleId?: string | null, text?: string | null, type?: string | null, size?: 'small' | 'normal', dim?: boolean }>()
const open = ref(false)
const src = computed(() => (props.oracleId ? `/img/${props.size ?? 'small'}/${props.oracleId}` : null))
</script>

<template>
  <article class="tile-card" :class="{ dim }">
    <button v-if="src" type="button" class="img" :aria-label="`Ver texto de ${name}`" @click="open = !open">
      <img :src="src" :alt="name" loading="lazy" decoding="async" width="146" height="204">
    </button>
    <div v-else class="img noimg" aria-hidden="true">{{ name }}</div>
    <div class="body">
      <strong class="name">{{ name }}</strong>
      <span v-if="type" class="small muted type">{{ type }}</span>
      <slot />
      <button v-if="text" type="button" class="btn link small" @click="open = !open">{{ open ? 'Ocultar texto' : 'Qué hace' }}</button>
      <p v-if="open && text" class="text small">{{ text }}</p>
    </div>
  </article>
</template>

<style scoped>
.tile-card { display: grid; grid-template-columns: 88px minmax(0, 1fr); gap: 12px; padding: 10px; border-radius: 12px; background: var(--sf); border: 1px solid var(--ln); align-items: start; }
.tile-card.dim { opacity: .55; }
.img { padding: 0; border: 0; background: none; cursor: pointer; border-radius: 6px; overflow: hidden; aspect-ratio: 146 / 204; width: 88px; }
.img img { width: 100%; height: 100%; object-fit: cover; display: block; }
.noimg { display: grid; place-items: center; background: var(--bg); color: var(--mu); font-size: 11px; text-align: center; padding: 6px; border: 1px dashed var(--ln); }
.body { display: flex; flex-direction: column; gap: 4px; }
.name { line-height: 1.25; }
.type { line-height: 1.3; }
.text { white-space: pre-wrap; background: var(--bg); padding: 8px; border-radius: 8px; margin: 0; }
</style>
