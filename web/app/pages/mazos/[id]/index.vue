<script setup lang="ts">
const route = useRoute()
const id = computed(() => route.params.id as string)
const { data, refresh, error: loadError } = await useFetch(() => `/api/decks/${id.value}`)
const { data: me } = useMe()
useHead(() => ({ title: data.value?.deck.name ?? 'Mazo' }))

const TABS = [['analisis', 'Análisis'], ['edhrec', 'EDHREC'], ['cartas', 'Cartas'], ['bitacora', 'Bitácora'], ['historial', 'Historial']] as const
const tab = computed(() => (route.query.tab as string) || 'analisis')
const ROLE_OPTIONS = [['ramp', 'Ramp'], ['robo', 'Robo'], ['removal', 'Removal'], ['wipes', 'Wipes'], ['proteccion', 'Protección'], ['tutores', 'Tutores'], ['counters', 'Counters']]
const ROLE_LABEL: Record<string, string> = Object.fromEntries(ROLE_OPTIONS)
const MANA: Record<string, string> = { W: 'Blanco', U: 'Azul', B: 'Negro', R: 'Rojo', G: 'Verde' }
const LIST_LABEL: Record<string, string> = { game_changers: 'Game Changers', tutores: 'Tutores', turnos_extra: 'Turnos extra', combos_2: 'Combos de 2 cartas', destruccion_tierras: 'Destrucción masiva de tierras' }

const msg = ref(''), err = ref('')
async function act(fn: () => Promise<unknown>, ok = '') {
  msg.value = ''; err.value = ''
  try { await fn(); msg.value = ok; await refresh() } catch (e: any) { err.value = e.message }
}
const setTier = (tier: string) => act(() => adminCall(`/api/admin/decks/${id.value}`, { method: 'PATCH', body: { tier } }), 'Nivel actualizado')
const setPlaysAs = (v: string) => act(() => adminCall(`/api/admin/decks/${id.value}`, { method: 'PATCH', body: { bracketOverride: v ? Number(v) : null } }), 'Guardado. Las sugerencias lo usan desde el próximo job.')
const note = ref('')
const addNote = () => act(async () => { await adminCall('/api/admin/journal', { body: { deckId: Number(id.value), body: note.value } }); note.value = '' }, 'Nota guardada')
const delNote = (nid: number) => act(() => adminCall(`/api/admin/journal/${nid}`, { method: 'DELETE' }))
const editing = ref<string | null>(null)
const draftRoles = ref<string[]>([])
function editRoles(c: any) { editing.value = c.name; draftRoles.value = [...c.roles] }
const saveRoles = (name: string, roles: string[] | null) =>
  act(async () => { await adminCall('/api/admin/roles', { method: 'PUT', body: { card: name, roles } }); editing.value = null }, 'Funciones corregidas')

const official = computed(() => data.value?.bracket?.computed ?? null)
const playsAs = computed(() => data.value?.deck.bracketOverride ?? null)
const target = ref<string>('')
watchEffect(() => {
  if (!target.value && data.value) target.value = String(playsAs.value ?? Math.min(4, (official.value ?? 2) + 1))
})
const plan = computed(() => data.value?.bracketPlan?.targets?.[target.value] ?? null)
const removeLists = computed(() => Object.entries<any>(plan.value?.remove ?? {}).filter(([, l]) => l.length))
const addLists = computed(() => Object.entries<any>(plan.value?.add ?? {}).filter(([, l]) => l.length))

const maxRole = computed(() => Math.max(1, ...(data.value?.analysis.roles ?? []).map((r: any) => Math.max(r.have, r.avg ?? 0))))
const maxCurve = computed(() => Math.max(1, ...(data.value?.analysis.curve.buckets ?? [1])))
const view = useCookie<'galeria' | 'lista'>('vista_cartas', { default: () => 'galeria' })
const TYPE_ORDER = ['Commander', 'Creature', 'Planeswalker', 'Instant', 'Sorcery', 'Artifact', 'Enchantment', 'Battle', 'Land']
const TYPE_LABEL: Record<string, string> = { Commander: 'Comandante', Creature: 'Criaturas', Planeswalker: 'Planeswalkers', Instant: 'Instantáneos', Sorcery: 'Conjuros', Artifact: 'Artefactos', Enchantment: 'Encantamientos', Battle: 'Batallas', Land: 'Tierras', Other: 'Otras' }
const groups = computed(() => {
  const g: Record<string, any[]> = {}
  for (const c of data.value?.cards ?? []) {
    const key = c.section === 'commander' ? 'Commander' : TYPE_ORDER.find(t => (c.type ?? '').split('—')[0]!.includes(t)) ?? 'Other'
    ;(g[key] ??= []).push(c)
  }
  return [...TYPE_ORDER, 'Other'].filter(k => g[k]?.length).map(k => ({ key: k, label: TYPE_LABEL[k], cards: g[k]!.sort((a, b) => (a.cmc ?? 0) - (b.cmc ?? 0) || a.name.localeCompare(b.name)), count: g[k]!.reduce((a, c) => a + c.quantity, 0) }))
})
const where = (c: any) => [...(c.in_decks?.length ? [`en ${c.in_decks.map((d: string) => d.split(',')[0]).join(', ')}`] : []), ...(c.free ? [`${c.free} libre(s)`] : [])].join(' · ')
</script>

<template>
  <main v-if="data" class="wrap">
    <NuxtLink to="/" class="small">‹ Mis mazos</NuxtLink>
    <div class="between" style="align-items: flex-end">
      <div class="stack" style="gap: 6px">
        <ManaPips :identity="data.deck.identity" :size="24" />
        <h1>{{ data.deck.name }}</h1>
        <p class="muted">{{ TIER_LABEL[data.deck.tier] }} · <span :style="{ color: data.deck.total !== 100 ? 'var(--wn)' : undefined }">{{ data.deck.total }} cartas</span> · actualizado {{ fmtDate(data.deck.updatedAt) }}</p>
      </div>
      <div class="row">
        <div class="tile"><span class="small muted">Bracket oficial</span><b>{{ official ?? '—' }}</b></div>
        <div class="tile"><span class="small muted">Lo juegas en</span><b>{{ playsAs ?? '—' }}</b></div>
        <div class="tile"><span class="small muted">Precio Card Kingdom</span><b class="num">{{ fmtClp(data.deck.clp) }}</b></div>
      </div>
    </div>

    <div class="row">
      <NuxtLink :to="`/mazos/${id}/actualizar`" class="btn primary">Actualizar lista</NuxtLink>
      <template v-if="me?.admin">
        <label class="field inline">Nivel
          <select :value="data.deck.tier" @change="setTier(($event.target as HTMLSelectElement).value)"><option value="principal">Principal</option><option value="secundario">Secundario</option></select>
        </label>
        <label class="field inline">Lo juego en bracket
          <select :value="playsAs ?? ''" @change="setPlaysAs(($event.target as HTMLSelectElement).value)"><option value="">Igual al oficial</option><option v-for="b in [1, 2, 3, 4, 5]" :key="b" :value="b">{{ b }}</option></select>
        </label>
      </template>
    </div>
    <p v-if="msg" class="note ok" role="status">{{ msg }}</p>
    <p v-if="err" class="note err" role="alert">{{ err }}</p>

    <!-- Recortes para mazos sobre 100 -->
    <section v-if="data.cuts" class="card cuts">
      <div class="between">
        <h2>Sobran {{ data.cuts.excess }} carta{{ data.cuts.excess > 1 ? 's' : '' }} para llegar a 100</h2>
        <span class="small muted">Tu lista se respeta tal cual; esto es solo una sugerencia.</span>
      </div>
      <p class="small muted">Candidatas con menor encaje con el comandante. Pesa a favor de sacarlas que su función ya esté sobre el promedio de EDHREC, y en contra que el mazo esté corto en ella.</p>
      <p v-if="data.cuts.tied" class="note warn">{{ data.cuts.tied }} cartas empatan{{ data.cuts.no_edhrec_data ? ' sin datos en EDHREC para este comandante' : '' }}: los datos no permiten elegir entre ellas, así que eliges tú {{ data.cuts.tie_slots }}{{ data.cuts.recommended ? ` (además de las ${data.cuts.recommended} sugeridas)` : '' }}.</p>
      <div class="cards-grid">
        <CardTile v-for="c in data.cuts.candidates" :key="c.name" :name="c.name" :oracle-id="c.oracleId" :text="c.text" :type="c.type" :dim="!c.recommended && !c.tied">
          <span v-if="c.recommended" class="chip warn">Sugerida para salir</span>
          <span v-else-if="c.tied" class="chip">Empatada · decides tú</span>
          <PctBar :value="c.inclusion" label="Inclusión en EDHREC" />
          <SynergyChip :value="c.synergy" />
          <span v-for="s in c.surplus" :key="s.role" class="small" style="color: var(--gd)">{{ ROLE_LABEL[s.role] }}: tienes {{ s.have }}, promedio {{ s.avg }}</span>
          <span v-for="s in c.needed" :key="s.role" class="small" style="color: var(--wn)">{{ ROLE_LABEL[s.role] }}: tienes {{ s.have }}, promedio {{ s.avg }}</span>
        </CardTile>
      </div>
    </section>

    <nav class="tabs" aria-label="Secciones del mazo">
      <NuxtLink v-for="[k, l] in TABS" :key="k" :to="{ query: { tab: k } }" :class="{ on: tab === k }" replace>{{ l }}</NuxtLink>
    </nav>

    <!-- Análisis -->
    <template v-if="tab === 'analisis'">
      <div class="grid three">
        <section class="card">
          <h2>Funciones frente al promedio de EDHREC</h2>
          <p class="small muted">Barra = tu mazo · línea = mazo promedio de {{ data.edhrec ? `${data.edhrec.numDecks.toLocaleString('es-CL')} mazos` : 'EDHREC (aún sin datos)' }}</p>
          <div v-for="r in data.analysis.roles" :key="r.key" class="role">
            <span>{{ r.label }}</span>
            <span class="bar"><i :style="{ width: (r.have / maxRole * 100) + '%', background: r.deficit ? 'var(--wn)' : 'var(--gd)' }" /><em v-if="r.avg != null" :style="{ left: `calc(${r.avg / maxRole * 100}% - 1px)` }" /></span>
            <span class="num r">{{ r.have }} / {{ r.avg ?? '—' }}</span>
          </div>
          <p class="small muted">En naranjo, funciones bajo el promedio. Puedes corregir las funciones de una carta en la pestaña Cartas.</p>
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
          <p class="small muted">Barra llena = tierras que dan ese color · barra clara = símbolos de coste.</p>
        </section>
        <section class="card">
          <h2>Bracket oficial {{ official ?? '—' }}</h2>
          <p class="small muted">Solo cuenta los criterios oficiales; no mide la sinergia ni lo fuerte que rinde el mazo. {{ playsAs ? `Tú lo juegas en bracket ${playsAs}.` : '' }}</p>
          <p v-if="!data.bracket" class="note warn">Se calcula en el próximo job diario.</p>
          <div v-for="c in data.bracket?.criteria ?? []" :key="c.key" class="line">
            <div class="between"><span>{{ c.label }}</span><b class="num" :style="{ color: c.count && c.key !== 'tutores' ? 'var(--wn)' : 'var(--gd)' }">{{ c.count }}</b></div>
            <span v-if="c.cards.length" class="small muted">{{ c.cards.join(', ') }}</span>
          </div>
          <p v-for="r in data.bracket?.reasons ?? []" :key="r" class="small muted">· {{ r }}</p>
        </section>
      </div>

      <section v-if="data.bracketPlan" class="card">
        <div class="between">
          <h2>Para jugarlo en bracket oficial…</h2>
          <div class="seg" role="radiogroup" aria-label="Bracket objetivo">
            <button v-for="b in ['2', '3', '4']" :key="b" type="button" role="radio" :aria-checked="target === b" :class="{ on: target === b }" @click="target = b">Bracket {{ b }}</button>
          </div>
        </div>
        <p class="small muted">Qué sacar o agregar para cumplir los criterios oficiales de ese bracket, sin importar la sinergia. Lo agregable sale de las cartas más jugadas con este comandante en EDHREC; no incluye piezas de combo.</p>
        <p v-if="plan && plan.gc_slots != null && target !== '2'" class="note ok">Puedes tener {{ target === '3' ? 'hasta 3' : 'cualquier cantidad de' }} Game Changers; hoy tienes {{ data.bracketPlan.current.game_changers }}{{ target === '3' ? ` (quedan ${plan.gc_slots} cupos)` : '' }}.</p>
        <p v-if="plan && !removeLists.length && target !== '4'" class="note ok">Hoy ya cumple los criterios de bracket {{ target }}: no hay que sacar nada.</p>
        <div v-for="[k, list] in removeLists" :key="'r' + k" class="stack">
          <h3 style="color: var(--rd)">Sacar · {{ LIST_LABEL[k] }}</h3>
          <div class="cards-grid">
            <CardTile v-for="c in list" :key="c.name" :name="c.name" :oracle-id="c.oracleId" :text="c.text" :type="c.type" />
          </div>
        </div>
        <div v-for="[k, list] in addLists" :key="'a' + k" class="stack">
          <h3 style="color: var(--gd)">Puedes agregar · {{ LIST_LABEL[k] }}</h3>
          <div class="cards-grid">
            <CardTile v-for="c in list" :key="c.name" :name="c.name" :oracle-id="c.oracleId" :text="c.text" :type="c.type">
              <PctBar :value="c.inclusion" label="Inclusión en EDHREC" />
              <div class="row"><SynergyChip :value="c.synergy" /><span class="small num">{{ fmtClp(c.clp) }}</span></div>
              <span v-if="where(c)" class="chip ac">{{ where(c) }}</span>
            </CardTile>
          </div>
        </div>
      </section>

      <section class="card">
        <h2>Combos (Commander Spellbook)</h2>
        <p class="small muted">Informativo: los combos que ya están en el mazo y los que quedan a una carta. Las sugerencias no te empujan a completarlos.</p>
        <p v-if="!data.combos.length" class="small muted">Sin combos registrados.</p>
        <div class="combo-grid">
          <div v-for="c in data.combos" :key="c.id" class="combo" :class="c.kind">
            <span class="chip" :class="c.kind === 'casi' ? 'warn' : 'ac'">{{ c.kind === 'casi' ? `Falta ${c.missing.join(', ')}` : 'Ya en el mazo' }}</span>
            <p><b>{{ c.cards.join(' + ') }}</b></p>
            <p class="small muted">{{ c.produces }}</p>
          </div>
        </div>
      </section>
    </template>

    <!-- EDHREC -->
    <template v-else-if="tab === 'edhrec'">
      <p v-if="!data.edhrec" class="note warn">EDHREC se descarga en el próximo job diario.</p>
      <template v-else>
        <section class="card">
          <h2>Muy jugadas con este comandante y que no tienes</h2>
          <p class="small muted">Barra = % de {{ data.edhrec.numDecks.toLocaleString('es-CL') }} mazos que la juegan<span v-if="data.edhrec.smallSample"> · muestra pequeña: tómalo con cuidado</span>. Toca la imagen para ver qué hace.</p>
          <div class="cards-grid">
            <CardTile v-for="c in data.edhrec.popularMissing" :key="c.name" :name="c.name" :oracle-id="c.oracleId" :text="c.text" :type="c.type">
              <PctBar :value="c.inclusion" label="Inclusión en EDHREC" />
              <div class="row"><SynergyChip :value="c.synergy" /><span class="small num">{{ fmtClp(c.clp) }}</span></div>
            </CardTile>
          </div>
        </section>
        <section class="card">
          <h2>Tuyas y poco jugadas con este comandante</h2>
          <p class="small muted">Que una carta sea poco jugada no la hace mala: tu bitácora dice por qué la elegiste.</p>
          <div class="cards-grid">
            <CardTile v-for="c in data.edhrec.leastPlayed" :key="c.name" :name="c.name" :oracle-id="c.oracleId" :text="c.text" :type="c.type">
              <PctBar :value="c.inclusion" label="Inclusión en EDHREC" />
              <SynergyChip :value="c.synergy" />
            </CardTile>
          </div>
          <p class="small muted">Datos de EDHREC del {{ fmtDate(data.edhrec.fetchedAt) }} · <a :href="`https://edhrec.com/commanders/${data.edhrec.slug}`" target="_blank" rel="noopener">ver en EDHREC</a></p>
        </section>
      </template>
    </template>

    <!-- Cartas -->
    <section v-else-if="tab === 'cartas'" class="stack">
      <div class="seg" role="radiogroup" aria-label="Vista">
        <button type="button" role="radio" :aria-checked="view === 'galeria'" :class="{ on: view === 'galeria' }" @click="view = 'galeria'">Galería</button>
        <button type="button" role="radio" :aria-checked="view === 'lista'" :class="{ on: view === 'lista' }" @click="view = 'lista'">Lista</button>
      </div>
      <template v-if="view === 'galeria'">
        <div v-for="g in groups" :key="g.key" class="stack">
          <h2>{{ g.label }} <span class="muted small">· {{ g.count }}</span></h2>
          <div class="gallery">
            <figure v-for="c in g.cards" :key="c.section + c.name" class="gcard">
              <img v-if="c.oracleId" :src="`/img/small/${c.oracleId}`" :alt="c.name" loading="lazy" decoding="async" width="146" height="204">
              <div v-else class="gph">{{ c.name }}</div>
              <figcaption class="small">{{ c.quantity > 1 ? `${c.quantity} × ` : '' }}{{ c.name }}<span v-if="c.gameChanger" class="chip warn">GC</span></figcaption>
            </figure>
          </div>
        </div>
      </template>
      <div v-else class="card"><div class="scroll"><table>
        <thead><tr><th>Carta</th><th>Tipo</th><th>Funciones</th><th class="r">Inclusión</th><th class="r">Precio</th></tr></thead>
        <tbody>
          <tr v-for="c in data.cards" :key="c.section + c.name">
            <td>{{ c.quantity > 1 ? `${c.quantity} × ` : '' }}{{ c.name }} <span v-if="c.section === 'commander'" class="chip ac">Comandante</span> <span v-if="c.gameChanger" class="chip warn">Game Changer</span><span v-if="c.missingData" class="chip warn">Sin datos</span></td>
            <td class="small muted">{{ c.type }}</td>
            <td>
              <template v-if="editing === c.name">
                <span class="row small"><label v-for="[k, l] in ROLE_OPTIONS" :key="k"><input v-model="draftRoles" type="checkbox" :value="k"> {{ l }}</label></span>
                <span class="row"><button class="btn link" type="button" @click="saveRoles(c.name, draftRoles)">Guardar</button><button class="btn link" type="button" @click="saveRoles(c.name, null)">Volver a Scryfall</button><button class="btn link" type="button" @click="editing = null">Cancelar</button></span>
              </template>
              <template v-else>
                <span class="small">{{ c.roles.map((r: string) => ROLE_LABEL[r]).join(', ') || '—' }}<span v-if="c.rolesOverride" class="muted"> (tuyo)</span></span>
                <button v-if="me?.admin" class="btn link small" type="button" @click="editRoles(c)">Corregir</button>
              </template>
            </td>
            <td class="r num">{{ fmtPct(c.inclusion) }}</td>
            <td class="r num">{{ fmtClp(c.clp) }}</td>
          </tr>
        </tbody>
      </table></div></div>
    </section>

    <!-- Bitácora -->
    <section v-else-if="tab === 'bitacora'" class="stack" style="max-width: 760px">
      <div v-if="me?.admin" class="card">
        <label class="field">Nueva nota<textarea v-model="note" rows="4" placeholder="¿Qué pasó en la partida? ¿Por qué cambiaste algo?" style="font-family: var(--font); font-size: 16px; min-height: 100px" /></label>
        <div class="between"><span class="small muted">Las cartas del mazo que nombres quedan ligadas a la nota.</span><button class="btn primary" type="button" :disabled="!note.trim()" @click="addNote">Guardar</button></div>
      </div>
      <p v-else class="small muted"><a href="/editar">Entra para editar</a> y escribir notas.</p>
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
.inline { flex-direction: row; align-items: center; }
.three { grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr)); }
.role { display: grid; grid-template-columns: 96px minmax(0, 1fr) 88px; gap: 10px; align-items: center; font-size: 14px; }
.r { text-align: right; }
.curve { display: grid; grid-template-columns: repeat(8, minmax(0, 1fr)); gap: 8px; align-items: end; min-height: 160px; }
.col { display: flex; flex-direction: column; align-items: center; justify-content: flex-end; gap: 4px; }
.colbar { width: 100%; background: var(--ac); border-radius: 6px 6px 0 0; min-height: 2px; }
.line { padding: 8px 0; border-bottom: 1px solid var(--ln); font-size: 14px; display: flex; flex-direction: column; gap: 2px; }
.cuts { border-color: var(--wn); }
.cards-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 300px), 1fr)); gap: 10px; }
.combo-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 280px), 1fr)); gap: 10px; }
.combo { padding: 12px; border-radius: 10px; border: 1px solid var(--ln); display: flex; flex-direction: column; gap: 6px; font-size: 14px; }
.combo.incluido { border-color: var(--ac); background: var(--acs); }
.seg { display: inline-flex; border: 1px solid var(--ln); border-radius: 10px; overflow: hidden; align-self: flex-start; }
.seg button { min-height: 40px; padding: 0 14px; border: 0; background: var(--sf); color: var(--mu); cursor: pointer; }
.seg button.on { background: var(--ac); color: var(--sf); font-weight: 600; }
.gallery { display: grid; grid-template-columns: repeat(auto-fill, minmax(118px, 1fr)); gap: 12px; }
.gcard { margin: 0; display: flex; flex-direction: column; gap: 4px; }
.gcard img, .gph { width: 100%; aspect-ratio: 146 / 204; border-radius: 6px; object-fit: cover; background: var(--bg); }
.gph { display: grid; place-items: center; text-align: center; padding: 8px; font-size: 12px; color: var(--mu); border: 1px dashed var(--ln); }
.gcard figcaption { line-height: 1.25; display: flex; gap: 4px; flex-wrap: wrap; align-items: center; }
</style>
