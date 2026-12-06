<script setup lang="ts">
const route = useRoute()
const id = computed(() => route.params.id as string)
const { data, refresh, error: loadError } = await useFetch(() => `/api/decks/${id.value}`)
const { data: me } = useMe()
useHead(() => ({ title: data.value?.deck.name ?? 'Mazo' }))

const TABS = [['analisis', 'Análisis'], ['edhrec', 'EDHREC'], ['cartas', 'Cartas'], ['bitacora', 'Bitácora'], ['historial', 'Historial']] as const
const tab = computed(() => (route.query.tab as string) || 'analisis')
const ROLE_OPTIONS = [['ramp', 'Ramp'], ['robo', 'Robo'], ['removal', 'Removal'], ['wipes', 'Wipes'], ['proteccion', 'Protección'], ['tutores', 'Tutores'], ['counters', 'Counters']]

const msg = ref(''), err = ref('')
async function act(fn: () => Promise<unknown>, ok = '') {
  msg.value = ''; err.value = ''
  try { await fn(); msg.value = ok; await refresh() } catch (e: any) { err.value = e.message }
}
const setTier = (tier: string) => act(() => adminCall(`/api/admin/decks/${id.value}`, { method: 'PATCH', body: { tier } }), 'Nivel actualizado')
const setBracket = (v: string) => act(() => adminCall(`/api/admin/decks/${id.value}`, { method: 'PATCH', body: { bracketOverride: v ? Number(v) : null } }), 'Bracket guardado')
const note = ref('')
const addNote = () => act(async () => { await adminCall('/api/admin/journal', { body: { deckId: Number(id.value), body: note.value } }); note.value = '' }, 'Nota guardada')
const delNote = (nid: number) => act(() => adminCall(`/api/admin/journal/${nid}`, { method: 'DELETE' }))
const editing = ref<string | null>(null)
const draftRoles = ref<string[]>([])
function editRoles(c: any) { editing.value = c.name; draftRoles.value = [...c.roles] }
const saveRoles = (name: string, roles: string[] | null) =>
  act(async () => { await adminCall('/api/admin/roles', { method: 'PUT', body: { card: name, roles } }); editing.value = null }, 'Funciones corregidas')

const maxRole = computed(() => Math.max(1, ...(data.value?.analysis.roles ?? []).map((r: any) => Math.max(r.have, r.avg ?? 0))))
const maxCurve = computed(() => Math.max(1, ...(data.value?.analysis.curve.buckets ?? [1])))
const MANA: Record<string, string> = { W: 'Blanco', U: 'Azul', B: 'Negro', R: 'Rojo', G: 'Verde' }
const sortedCards = computed(() => [...(data.value?.cards ?? [])].sort((a: any, b: any) => (a.section === 'commander' ? -1 : 0) - (b.section === 'commander' ? -1 : 0) || (a.type ?? '').localeCompare(b.type ?? '') || a.name.localeCompare(b.name)))
</script>

<template>
  <main v-if="data" class="wrap">
    <NuxtLink to="/" class="small">‹ Mis mazos</NuxtLink>
    <div class="between" style="align-items: flex-end">
      <div class="stack" style="gap: 6px">
        <ManaPips :identity="data.deck.identity" :size="24" />
        <h1>{{ data.deck.name }}</h1>
        <p class="muted">{{ TIER_LABEL[data.deck.tier] }} · <span :style="{ color: data.deck.building ? 'var(--wn)' : undefined }">{{ data.deck.total }}/100 cartas</span> · actualizado {{ fmtDate(data.deck.updatedAt) }}</p>
      </div>
      <div class="row">
        <div class="tile"><span class="small muted">Bracket {{ data.deck.bracketOverride ? '(tuyo)' : 'calculado' }}</span><b>{{ data.deck.bracketOverride ?? data.bracket?.computed ?? '—' }}</b></div>
        <div class="tile"><span class="small muted">Game Changers</span><b>{{ data.bracket?.criteria?.find((c: any) => c.key === 'game_changers')?.count ?? '—' }}</b></div>
        <div class="tile"><span class="small muted">Precio Card Kingdom</span><b class="num">{{ fmtClp(data.deck.clp) }}</b></div>
      </div>
    </div>

    <div class="row">
      <NuxtLink :to="`/mazos/${id}/actualizar`" class="btn primary">Actualizar lista</NuxtLink>
      <template v-if="me?.admin">
        <label class="field" style="flex-direction: row; align-items: center">Nivel
          <select :value="data.deck.tier" @change="setTier(($event.target as HTMLSelectElement).value)"><option value="principal">Principal</option><option value="secundario">Secundario</option></select>
        </label>
        <label class="field" style="flex-direction: row; align-items: center">Corregir bracket
          <select :value="data.deck.bracketOverride ?? ''" @change="setBracket(($event.target as HTMLSelectElement).value)"><option value="">Usar el calculado</option><option v-for="b in [1, 2, 3, 4, 5]" :key="b" :value="b">{{ b }}</option></select>
        </label>
      </template>
    </div>
    <p v-if="msg" class="note ok" role="status">{{ msg }}</p>
    <p v-if="err" class="note err" role="alert">{{ err }}</p>

    <nav class="tabs" aria-label="Secciones del mazo">
      <NuxtLink v-for="[k, l] in TABS" :key="k" :to="{ query: { tab: k } }" :class="{ on: tab === k }" replace>{{ l }}</NuxtLink>
    </nav>

    <!-- Análisis -->
    <div v-if="tab === 'analisis'" class="grid">
      <section class="card">
        <h2>Funciones frente al promedio de EDHREC</h2>
        <p class="small muted">Barra = tu mazo · línea = mazo promedio de {{ data.edhrec ? `${data.edhrec.numDecks} mazos` : 'EDHREC (aún sin datos)' }}</p>
        <div v-for="r in data.analysis.roles" :key="r.key" class="role">
          <span>{{ r.label }}</span>
          <span class="bar"><i :style="{ width: (r.have / maxRole * 100) + '%', background: r.deficit ? 'var(--wn)' : 'var(--gd)' }" /><em v-if="r.avg != null" :style="{ left: `calc(${r.avg / maxRole * 100}% - 1px)` }" /></span>
          <span class="num r">{{ r.have }} / {{ r.avg ?? '—' }}</span>
        </div>
        <p class="small muted">En naranjo, funciones bajo el promedio: ahí el motor busca cartas en tus otros mazos. Las funciones salen de las etiquetas de Scryfall; puedes corregirlas en la pestaña Cartas.</p>
      </section>
      <section class="card">
        <h2>Curva de maná</h2>
        <p class="small muted">{{ data.analysis.curve.spells }} hechizos · {{ data.analysis.curve.lands }} tierras · coste promedio {{ fmtNum(data.analysis.curve.avg) }}</p>
        <div class="curve">
          <div v-for="(n, i) in data.analysis.curve.buckets" :key="i" class="col">
            <span class="num small">{{ n }}</span>
            <span class="colbar" :style="{ height: (n / maxCurve * 120) + 'px' }" />
            <span class="small muted">{{ i === 7 ? '7+' : i }}</span>
          </div>
        </div>
        <h3>Fuentes de color frente a símbolos de coste</h3>
        <div v-for="c in data.analysis.colors" :key="c.color" class="role">
          <span>{{ MANA[c.color] }}</span>
          <span class="stack" style="gap: 3px"><span class="bar" style="height: 8px"><i :style="{ width: c.sourcesPct + '%', background: `var(--mana-${c.color})` }" /></span><span class="bar" style="height: 8px"><i :style="{ width: c.symbolsPct + '%', background: `var(--mana-${c.color})`, opacity: 0.45 }" /></span></span>
          <span class="num r">{{ c.sourcesPct }} % · {{ c.symbolsPct }} %</span>
        </div>
        <p class="small muted">Barra llena = tierras que dan ese color ({{ data.analysis.colors.map((c: any) => c.sources).join(' / ') }}) · barra clara = símbolos de coste.</p>
      </section>
      <section class="card">
        <h2>Bracket {{ data.bracket?.level ?? '—' }}: criterios oficiales</h2>
        <p class="small muted">Game Changers: marca oficial en Scryfall · combos: Commander Spellbook{{ data.bracket ? ` · calculado ${fmtDate(data.bracket.at)}` : '' }}</p>
        <p v-if="!data.bracket" class="note warn">Se calcula en el próximo job diario.</p>
        <div v-for="c in data.bracket?.criteria ?? []" :key="c.key" class="between line">
          <span>{{ c.label }}</span>
          <span class="num" :style="{ color: c.count && c.key !== 'tutores' ? 'var(--wn)' : 'var(--gd)' }">{{ c.count }}</span>
          <span v-if="c.cards.length" class="small muted" style="flex-basis: 100%">{{ c.cards.join(', ') }}</span>
        </div>
        <p v-for="r in data.bracket?.reasons ?? []" :key="r" class="small muted">· {{ r }}</p>
      </section>
      <section class="card">
        <h2>Combos (Commander Spellbook)</h2>
        <p v-if="!data.combos.length" class="small muted">Sin combos registrados.</p>
        <div v-for="c in data.combos" :key="c.id" class="line">
          <span class="chip" :class="c.kind === 'casi' ? 'warn' : 'ac'">{{ c.kind === 'casi' ? `Falta ${c.missing.join(', ')}` : 'En el mazo' }}</span>
          <p>{{ c.cards.join(' + ') }}</p>
          <p class="small muted">{{ c.produces }}</p>
        </div>
      </section>
    </div>

    <!-- EDHREC -->
    <div v-else-if="tab === 'edhrec'" class="grid">
      <p v-if="!data.edhrec" class="note warn">EDHREC se descarga en el próximo job diario.</p>
      <template v-else>
        <section class="card">
          <h2>Muy jugadas con este comandante y que no tienes</h2>
          <p class="small muted">Inclusión = % de {{ data.edhrec.numDecks }} mazos que la juegan<span v-if="data.edhrec.smallSample"> · muestra pequeña: tómalo con cuidado</span></p>
          <div class="scroll"><table>
            <thead><tr><th>Carta</th><th class="r">Inclusión</th><th class="r">Sinergia</th><th class="r">Precio</th></tr></thead>
            <tbody><tr v-for="c in data.edhrec.popularMissing" :key="c.name"><td>{{ c.name }}</td><td class="r num">{{ fmtPct(c.inclusion) }}</td><td class="r num">{{ fmtNum(c.synergy, true) }}</td><td class="r num">{{ fmtClp(c.clp) }}</td></tr></tbody>
          </table></div>
        </section>
        <section class="card">
          <h2>Tuyas y poco jugadas con este comandante</h2>
          <p class="small muted">Que una carta sea poco jugada no la hace mala: tu bitácora dice por qué la elegiste.</p>
          <div class="scroll"><table>
            <thead><tr><th>Carta</th><th class="r">Inclusión</th></tr></thead>
            <tbody><tr v-for="c in data.edhrec.leastPlayed" :key="c.name"><td>{{ c.name }}</td><td class="r num">{{ fmtPct(c.inclusion) }}</td></tr></tbody>
          </table></div>
          <p class="small muted">Datos de EDHREC del {{ fmtDate(data.edhrec.fetchedAt) }} · <a :href="`https://edhrec.com/commanders/${data.edhrec.slug}`" target="_blank" rel="noopener">ver en EDHREC</a></p>
        </section>
      </template>
    </div>

    <!-- Cartas -->
    <section v-else-if="tab === 'cartas'" class="card">
      <div class="scroll"><table>
        <thead><tr><th>Carta</th><th>Tipo</th><th>Funciones</th><th class="r">Inclusión</th><th class="r">Precio</th></tr></thead>
        <tbody>
          <tr v-for="c in sortedCards" :key="c.section + c.name">
            <td>{{ c.quantity > 1 ? `${c.quantity} × ` : '' }}{{ c.name }} <span v-if="c.section === 'commander'" class="chip ac">Comandante</span> <span v-if="c.gameChanger" class="chip warn">Game Changer</span><span v-if="c.missingData" class="chip warn">Sin datos</span></td>
            <td class="small muted">{{ c.type }}</td>
            <td>
              <template v-if="editing === c.name">
                <span class="row small"><label v-for="[k, l] in ROLE_OPTIONS" :key="k"><input v-model="draftRoles" type="checkbox" :value="k"> {{ l }}</label></span>
                <span class="row"><button class="btn link" type="button" @click="saveRoles(c.name, draftRoles)">Guardar</button><button class="btn link" type="button" @click="saveRoles(c.name, null)">Volver a Scryfall</button><button class="btn link" type="button" @click="editing = null">Cancelar</button></span>
              </template>
              <template v-else>
                <span class="small">{{ c.roles.join(', ') || '—' }}<span v-if="c.rolesOverride" class="muted"> (tuyo)</span></span>
                <button v-if="me?.admin" class="btn link small" type="button" @click="editRoles(c)">Corregir</button>
              </template>
            </td>
            <td class="r num">{{ fmtPct(c.inclusion) }}</td>
            <td class="r num">{{ fmtClp(c.clp) }}</td>
          </tr>
        </tbody>
      </table></div>
    </section>

    <!-- Bitácora -->
    <section v-else-if="tab === 'bitacora'" class="stack" style="max-width: 760px">
      <div v-if="me?.admin" class="card">
        <label class="field">Nueva nota<textarea v-model="note" rows="4" placeholder="¿Qué pasó en la partida? ¿Por qué cambiaste algo?" style="font-family: var(--font); font-size: 16px; min-height: 100px" /></label>
        <div class="between"><span class="small muted">Las cartas del mazo que nombres quedan ligadas a la nota.</span><button class="btn primary" type="button" :disabled="!note.trim()" @click="addNote">Guardar</button></div>
      </div>
      <p v-else class="small muted">Entra para editar y poder escribir notas.</p>
      <article v-for="j in data.journal" :key="j.id" class="card">
        <div class="between small muted"><span>Nota</span><span>{{ fmtDate(j.created_at) }}</span></div>
        <p style="white-space: pre-wrap">{{ j.body }}</p>
        <div v-if="j.cards.length" class="row"><span v-for="c in j.cards" :key="c" class="chip ac">{{ c }}</span></div>
        <button v-if="me?.admin" class="btn link small" type="button" style="align-self: flex-start" @click="delNote(j.id)">Borrar</button>
      </article>
      <p v-if="!data.journal.length" class="muted small">Sin notas todavía.</p>
    </section>

    <!-- Historial -->
    <section v-else class="stack" style="max-width: 760px">
      <article v-for="v in data.history" :key="v.id" class="card" style="background: var(--chg)">
        <div class="between small muted"><span>Versión {{ v.id }}{{ v.note ? ` · ${v.note}` : '' }}</span><span>{{ fmtDate(v.created_at) }}</span></div>
        <p v-if="!v.changes.length" class="small muted">Lista inicial.</p>
        <div v-for="ch in v.changes" :key="ch.id" class="between">
          <span><b :style="{ color: ch.direction === 'in' ? 'var(--gd)' : 'var(--rd)' }">{{ ch.direction === 'in' ? '+' : '−' }}{{ ch.quantity }}</b> {{ ch.card_name }}</span>
          <span class="small muted">{{ ch.reason || 'sin motivo' }}</span>
        </div>
      </article>
    </section>
  </main>
  <main v-else class="wrap"><p class="note err">{{ loadError?.statusMessage || 'No se pudo cargar el mazo.' }}</p></main>
</template>

<style scoped>
.role { display: grid; grid-template-columns: 96px minmax(0, 1fr) 88px; gap: 10px; align-items: center; font-size: 14px; }
.r { text-align: right; }
.curve { display: grid; grid-template-columns: repeat(8, minmax(0, 1fr)); gap: 8px; align-items: end; min-height: 160px; }
.col { display: flex; flex-direction: column; align-items: center; justify-content: flex-end; gap: 4px; }
.colbar { width: 100%; background: var(--ac); border-radius: 6px 6px 0 0; min-height: 2px; }
.line { padding: 8px 0; border-bottom: 1px solid var(--ln); font-size: 14px; }
</style>
