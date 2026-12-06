<script setup lang="ts">
useHead({ title: 'Compras' })
const { data, refresh } = await useFetch('/api/shopping', { default: () => ({ items: [] as any[], totalClp: 0, totalUsd: 0, withoutPrice: 0, building: [] as any[], fx: null }) })
const { data: me } = useMe()
const card = ref(''), err = ref('')
async function add() {
  err.value = ''
  try { await adminCall('/api/admin/wishlist', { body: { card: card.value } }); card.value = ''; await refresh() } catch (e: any) { err.value = e.message }
}
async function remove(name: string) {
  err.value = ''
  try { await adminCall('/api/admin/wishlist', { body: { card: name, remove: true } }); await refresh() } catch (e: any) { err.value = e.message }
}
</script>

<template>
  <main class="wrap" style="max-width: 860px">
    <h1>Compras</h1>
    <div class="row">
      <div class="tile"><span class="small muted">Total estimado</span><b class="num">{{ fmtClp(data.totalClp) }}</b></div>
      <div class="tile"><span class="small muted">Cartas</span><b>{{ data.items.length }}</b></div>
      <div v-for="b in data.building" :key="b.id" class="tile"><span class="small muted">Faltan en {{ b.name.split(',')[0] }}</span><b>{{ b.missing }}</b></div>
    </div>
    <p class="small muted">Card Kingdom, impresión más barata no foil, × dólar observado{{ data.fx ? ` del ${fmtDate(data.fx.date)}` : '' }}. No incluye envío ni impuestos.{{ data.withoutPrice ? ` ${data.withoutPrice} carta(s) sin precio todavía.` : '' }}</p>
    <form v-if="me?.admin" class="row" @submit.prevent="add">
      <input v-model="card" class="add" placeholder="Agregar carta por nombre exacto" aria-label="Carta para agregar">
      <button class="btn primary" type="submit" :disabled="!card.trim()">Agregar</button>
    </form>
    <p v-if="err" class="note err" role="alert">{{ err }}</p>
    <section class="card">
      <p v-if="!data.items.length" class="muted small">La lista está vacía. Las sugerencias que decidas comprar llegan aquí.</p>
      <div class="scroll"><table v-if="data.items.length">
        <thead><tr><th>Carta</th><th>Para</th><th class="r">Precio</th><th /></tr></thead>
        <tbody>
          <tr v-for="i in data.items" :key="i.name">
            <td>{{ i.name }}<span v-if="i.source === 'scryfall'" class="small muted"> · precio de respaldo</span></td>
            <td class="small muted">{{ i.deck ?? '—' }}</td>
            <td class="r num">{{ fmtClp(i.clp) }}</td>
            <td class="r"><button v-if="me?.admin" class="btn link small" type="button" @click="remove(i.name)">Quitar</button></td>
          </tr>
        </tbody>
      </table></div>
    </section>
  </main>
</template>

<style scoped>
.add { flex: 1 1 240px; min-height: 44px; padding: 0 12px; border-radius: 10px; border: 1px solid var(--ln); background: var(--sf); }
.r { text-align: right; }
</style>
