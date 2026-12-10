<script setup lang="ts">
// Carta con imagen, nombre y datos en el slot. Imagen o nombre abren la ficha (el mismo modal de toda la web).
const props = defineProps<{ name: string, oracleId?: string | null, text?: string | null, type?: string | null, size?: 'small' | 'normal', dim?: boolean, list?: { name: string, oracleId?: string | null }[] }>()
const src = computed(() => (props.oracleId ? `/img/${props.size ?? 'small'}/${props.oracleId}` : null))
const { open } = useCardView()
const show = () => open({ name: props.name, oracleId: props.oracleId }, props.list ?? [])
</script>

<template>
  <article class="tile-card" :class="{ dim }">
    <button v-if="src" type="button" class="img" :aria-label="`Ver ficha de ${name}`" @click="show">
      <img :src="src" :alt="name" loading="lazy" decoding="async" width="146" height="204">
    </button>
    <button v-else type="button" class="img noimg" :aria-label="`Ver ficha de ${name}`" @click="show">{{ name }}</button>
    <div class="body">
      <button type="button" class="name" @click="show">{{ name }}</button>
      <span v-if="type" class="small muted type">{{ type }}</span>
      <slot />
    </div>
  </article>
</template>

<style scoped>
.tile-card { display: grid; grid-template-columns: 72px minmax(0, 1fr); gap: 12px; padding: 10px 0; border-bottom: 1px solid var(--ln); align-items: start; }
.tile-card.dim { opacity: .55; }
.img { padding: 0; border: 0; background: none; cursor: zoom-in; border-radius: 4px; overflow: hidden; aspect-ratio: 146 / 204; width: 72px; }
.img img { width: 100%; height: 100%; object-fit: cover; display: block; }
.noimg { display: grid; place-items: center; background: var(--chg); color: var(--mu); font-size: 11px; text-align: center; padding: 6px; }
.body { display: flex; flex-direction: column; gap: 4px; }
.name { all: unset; cursor: zoom-in; font-weight: 700; line-height: 1.25; }
.name:hover { text-decoration: underline; }
.name:focus-visible, .img:focus-visible { outline: 2px solid var(--ac); }
.type { line-height: 1.3; }
</style>
