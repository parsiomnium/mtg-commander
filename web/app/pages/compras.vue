<script setup lang="ts">
useHead({ title: 'Compras' })
const { data: me } = useMe()
const [{ data, refresh }, { data: news, refresh: refreshNews }] = await Promise.all([
  useApi('/api/shopping', { default: () => ({ items: [] as any[], pendingClp: 0, counts: {} as Record<string, number>, totalClp: 0, totalUsd: 0, withoutPrice: 0, building: [] as any[], fx: null }) }),
  useApi('/api/news', { default: () => ({ newCards: [] as any[], drops: [] as any[] }) }),
])
async function addNew(name: string, deckId: number) {
  if (!me.value?.admin) return navigateTo({ path: '/editar', query: { volver: '/compras' } })
  err.value = ''
  try { await adminCall('/api/admin/wishlist', { body: { card: name, deckId, note: 'Carta nueva' } }); await Promise.all([refresh(), refreshNews()]) } catch (e: any) { err.value = e.message }
}
async function dislikeNew(name: string) {
  if (!me.value?.admin) return navigateTo({ path: '/editar', query: { volver: '/compras' } })
  err.value = ''
  try { await adminCall('/api/admin/prefs', { method: 'PUT', body: { card: name, pref: 'no_me_gusta' } }); await refreshNews() } catch (e: any) { err.value = e.message }
}
const modalList = ref<any[]>([]), modalIdx = ref(-1)
function openCard(list: any[], i: number) { modalList.value = list; modalIdx.value = i }
const inList = computed(() => new Set(data.value.items.map((i: any) => i.name)))
const card = ref(''), err = ref('')
async function add() {
  err.value = ''
  try { await adminCall('/api/admin/wishlist', { body: { card: card.value } }); card.value = ''; await refresh() } catch (e: any) { err.value = e.message }
}
const STATES = [['pendiente', 'Por comprar'], ['comprada', 'Comprada'], ['en_camino', 'En camino'], ['llego', 'Llegó']] as const
const STATE_COLOR: Record<string, string> = { pendiente: 'var(--ink)', comprada: 'var(--ac)', en_camino: 'var(--ac)', llego: 'var(--gd)' }
async function setStatus(name: string, status: string) {
  err.value = ''
  try { await adminCall('/api/admin/wishlist', { body: { card: name, status } }); await refresh() } catch (e: any) { err.value = e.message }
}
async function remove(name: string) {
  err.value = ''
  try { await adminCall('/api/admin/wishlist', { body: { card: name, remove: true } }); await refresh() } catch (e: any) { err.value = e.message }
}
</script>

<template>
  <main class="wrap" style="max-width: 980px">
    <h1>Compras</h1>
    <div class="row">
      <div class="tile"><span class="small muted">Falta comprar</span><b class="num">{{ fmtClp(data.pendingClp) }}</b></div>
      <div v-for="[k, l] in STATES" :key="k" class="tile"><span class="small muted">{{ l }}</span><b :style="{ color: data.counts[k] ? STATE_COLOR[k] : 'var(--mu)' }">{{ data.counts[k] ?? 0 }}</b></div>
      <div v-for="b in data.building" :key="b.id" class="tile"><span class="small muted">Faltan en {{ b.name.split(',')[0] }}</span><b>{{ b.missing }}</b></div>
    </div>
    <p class="small muted">Card Kingdom, impresión más barata no foil, × dólar observado{{ data.fx ? ` del ${fmtDate(data.fx.date)}` : '' }}. No incluye envío ni impuestos.{{ data.withoutPrice ? ` ${data.withoutPrice} carta(s) sin precio todavía.` : '' }}</p>
    <form v-if="me?.admin" class="row" @submit.prevent="add">
      <input v-model="card" class="add" placeholder="Agregar carta por nombre exacto" aria-label="Carta para agregar">
      <button class="btn primary" type="submit" :disabled="!card.trim()">Agregar</button>
    </form>
    <p v-if="err" class="note err" role="alert">{{ err }}</p>
    <section class="card">
      <p v-if="!data.items.length" class="muted small">La lista está vacía. Las sugerencias marcadas para comprar llegan aquí.</p>
      <div class="scroll"><table v-if="data.items.length">
        <thead><tr><th>Carta</th><th>Para</th><th class="r">Precio</th><th class="r hide-sm">Cambio de precio</th><th>Estado</th><th /></tr></thead>
        <tbody>
          <tr v-for="(i, n) in data.items" :key="i.name" :class="{ done: i.status === 'llego' }">
            <td><button type="button" class="nameb" :aria-label="`Ver ${i.name} en grande`" @click="openCard(data.items, n)">{{ i.name }}</button><span v-if="i.source === 'scryfall'" class="small muted"> · precio de respaldo</span></td>
            <td class="small muted">{{ i.deck ?? '—' }}</td>
            <td class="r num">{{ fmtClp(i.clp) }}</td>
            <td class="r num hide-sm" :style="{ color: i.change == null ? 'var(--mu)' : i.change <= -10 ? 'var(--gd)' : i.change >= 10 ? 'var(--wn)' : 'var(--mu)' }">{{ i.change == null ? '—' : (i.change > 0 ? '+' : '') + i.change + '%' }}</td>
            <td>
              <select v-if="me?.admin" class="st" :value="i.status" :style="{ color: STATE_COLOR[i.status], borderColor: STATE_COLOR[i.status] }" :aria-label="`Estado de ${i.name}`" @change="setStatus(i.name, ($event.target as HTMLSelectElement).value)">
                <option v-for="[k, l] in STATES" :key="k" :value="k">{{ l }}</option>
              </select>
              <span v-else class="code small" :style="{ color: STATE_COLOR[i.status] }">{{ STATES.find(x => x[0] === i.status)?.[1] }}</span>
              <span v-if="i.statusAt && i.status !== 'pendiente'" class="small muted gsub">{{ fmtDate(i.statusAt) }}</span>
            </td>
            <td class="r"><button v-if="me?.admin" class="btn link small" type="button" @click="remove(i.name)">Quitar</button></td>
          </tr>
        </tbody>
      </table></div>
    </section>
    <section id="nuevas" class="card">
      <h2>Cartas nuevas para los comandantes</h2>
      <p class="small muted">Lista «New Cards» de EDHREC para cada comandante y para las estrategias elegidas, sin las que ya están en ese mazo. Se actualiza cada día.</p>
      <p v-if="!news.newCards.length" class="small muted">Nada nuevo por ahora.</p>
      <div v-else class="scroll"><table>
        <thead><tr><th /><th>Carta</th><th>Mazo</th><th class="hide-sm">Estrategia</th><th class="r">Se juega</th><th class="r">Precio</th><th /></tr></thead>
        <tbody>
          <tr v-for="(c, n) in news.newCards" :key="c.deckId + c.name">
            <td style="width: 44px"><button type="button" class="gopen" :aria-label="`Ver ${c.name} en grande`" @click="openCard(news.newCards, n)"><img v-if="c.oracleId" :src="`/img/small/${c.oracleId}`" alt="" width="36" height="50" loading="lazy" style="display: block; width: 36px; height: 50px; object-fit: cover; border-radius: 2px"></button></td>
            <td><button type="button" class="nameb" :aria-label="`Ver ${c.name} en grande`" @click="openCard(news.newCards, n)"><b>{{ c.name }}</b></button></td>
            <td class="code"><NuxtLink :to="`/mazos/${c.deckId}`" style="color: var(--ink)">{{ c.deck }}</NuxtLink></td>
            <td class="small muted hide-sm">{{ c.theme ?? 'general' }}</td>
            <td class="r num">{{ fmtPct(c.inclusion) }}</td>
            <td class="r num">{{ fmtClp(c.clp) }}</td>
            <td class="r" style="white-space: nowrap">
              <button v-if="!inList.has(c.name)" type="button" class="btn link code" @click="addNew(c.name, c.deckId)">+ Compras</button>
              <span v-else class="code muted">En lista</span>
              <button type="button" class="btn link code" style="color: var(--mu); margin-left: 10px" title="No me gusta" @click="dislikeNew(c.name)">✕</button>
            </td>
          </tr>
        </tbody>
      </table></div>
    </section>
    <CardByName v-model:index="modalIdx" :list="modalList" />
  </main>
</template>

<style scoped>
.add { flex: 1 1 240px; min-height: 44px; padding: 0 12px; border: 1px solid var(--ink); background: var(--sf); }
.r { text-align: right; }
.st { font: 700 12px/1 var(--code); text-transform: uppercase; letter-spacing: .04em; border: 1px solid; background: transparent; padding: 6px 8px; min-height: 32px; cursor: pointer; }
.gsub { display: block; margin-top: 3px; }
tr.done td { opacity: .6; }
tr.done td:nth-last-child(2) { opacity: 1; }
.nameb { all: unset; cursor: zoom-in; text-decoration: underline dotted; text-underline-offset: 3px; }
.gopen { all: unset; cursor: zoom-in; display: block; }
.nameb:focus-visible, .gopen:focus-visible { outline: 2px solid var(--ac); }
</style>
