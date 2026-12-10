<script setup lang="ts">
// El mismo modal de las cartas del mazo, para listas por nombre (colección, compras, búsqueda).
// Muestra al tiro lo que ya trae la lista y completa con /api/cards/info (texto, precio y dónde está).
const props = defineProps<{ list: any[], index: number }>()
const emit = defineEmits<{ 'update:index': [number] }>()
const ROLE_LABEL: Record<string, string> = { ramp: 'Ramp', robo: 'Robo', removal: 'Removal', wipes: 'Wipes', proteccion: 'Protección', tutores: 'Tutores', counters: 'Counters' }
const cache = reactive(new Map<string, any>())
const base = computed(() => (props.index >= 0 ? props.list[props.index] ?? null : null))
watch(base, async (b) => {
  if (!b || cache.has(b.name)) return
  try { cache.set(b.name, await $fetch('/api/cards/info', { query: { name: b.name } })) } catch { cache.set(b.name, {}) }
}, { immediate: true })
const card = computed(() => {
  const b = base.value
  if (!b) return null
  const info = cache.get(b.name) ?? {}
  const merged: any = { ...b }
  for (const [k, v] of Object.entries(info)) if (v != null && !(Array.isArray(v) && !v.length && Array.isArray(b[k]) && b[k].length)) merged[k] = v
  return merged
})
const loaded = computed(() => !!(base.value && cache.has(base.value.name)))
const short = (n: string) => n.split(',')[0]
</script>

<template>
  <CardModal :card="card" :role-label="ROLE_LABEL" :has-prev="index > 0" :has-next="index >= 0 && index < list.length - 1"
    @close="emit('update:index', -1)" @prev="emit('update:index', index - 1)" @next="emit('update:index', index + 1)">
    <div v-if="card" class="where small">
      <b>Dónde está:</b>
      <template v-if="loaded">
        <span>{{ card.free ? `${card.free} libre${card.free > 1 ? 's' : ''}` : 'sin copias libres' }}</span>
        <NuxtLink v-for="d in card.decks" :key="d.id" :to="`/mazos/${d.id}`" @click="emit('update:index', -1)">{{ short(d.name) }}{{ d.quantity > 1 ? ` ×${d.quantity}` : '' }}</NuxtLink>
        <span v-if="!card.free && !card.decks?.length" class="muted">no está en la colección</span>
      </template>
      <span v-else class="muted">cargando…</span>
    </div>
  </CardModal>
</template>

<style scoped>
.where { display: flex; gap: 10px; flex-wrap: wrap; align-items: baseline; }
.where a { color: var(--ink); }
</style>
