<script setup lang="ts">
import { BRACKETS, BRACKET_RULES_AT, GC_LIMIT, bracketName } from '~/utils/brackets'
const route = useRoute()
const id = computed(() => route.params.id as string)
const { data, refresh, error: loadError } = await useApi(() => `/api/decks/${id.value}`)
const { data: me } = useMe()
// Solo se edita un mazo propio. Sin sesión: pide entrar. Con sesión en otro perfil: solo lectura.
const canEdit = computed(() => !!(data.value?.deck as any)?.canEdit)
const readOnly = computed(() => !!me.value?.user && !canEdit.value)
function askEdit() {
  if (me.value?.user) { err.value = `Es un mazo de ${(data.value?.deck as any)?.owner?.name ?? 'otro perfil'}: puedes mirarlo, no editarlo.`; return }
  return navigateTo({ path: '/editar', query: { volver: route.fullPath } })
}
useHead(() => ({ title: data.value?.deck.name ?? 'Mazo' }))

const TABS = [['analisis', 'Análisis'], ['estrategia', 'Estrategia'], ['partidas', 'Partidas'], ['edhrec', 'EDHREC'], ['cartas', 'Cartas'], ['bitacora', 'Bitácora'], ['historial', 'Historial']] as const
const tab = computed(() => (route.query.tab as string) || 'analisis')
const ROLE_OPTIONS = [['ramp', 'Ramp'], ['robo', 'Robo'], ['removal', 'Removal'], ['wipes', 'Wipes'], ['proteccion', 'Protección'], ['tutores', 'Tutores'], ['counters', 'Counters']]
const ROLE_LABEL: Record<string, string> = Object.fromEntries(ROLE_OPTIONS)
const MANA: Record<string, string> = { W: 'Blanco', U: 'Azul', B: 'Negro', R: 'Rojo', G: 'Verde' }
const LIST_LABEL: Record<string, string> = { game_changers: 'Game Changers', mana_rapido: 'Maná rápido permanente', tutores: 'Tutores', turnos_extra: 'Turnos extra', combos_2: 'Combos de 2 cartas', destruccion_tierras: 'Destrucción masiva de tierras' }

const msg = ref(''), err = ref('')
// Lista de compras: para marcar las cartas que ya están y agregar desde EDHREC
const { data: shop, refresh: refreshShop } = await useApi('/api/shopping', { default: () => ({ items: [] as any[] }) })
const wish = computed(() => new Set((shop.value?.items ?? []).map((i: any) => i.name)))
async function addWish(card: string) {
  msg.value = ''; err.value = ''
  try { await adminCall('/api/admin/wishlist', { body: { card, deckId: Number(id.value), note: 'Desde EDHREC' } }); await refreshShop(); msg.value = `${card} agregada a Compras` } catch (e: any) { err.value = e.message }
}
const confirmDel = ref(false)
async function deleteDeck() {
  msg.value = ''; err.value = ''
  try { await adminCall(`/api/admin/decks/${id.value}`, { method: 'DELETE' }); await navigateTo('/') } catch (e: any) { err.value = e.message; confirmDel.value = false }
}
async function act(fn: () => Promise<unknown>, ok = '') {
  msg.value = ''; err.value = ''
  try { await fn(); msg.value = ok; await refresh() } catch (e: any) { err.value = e.message }
}
// Precon: elegir la lista oficial y volver a poner cartas que faltan
const pq = ref(''), pOpts = ref<any[]>([]), pBack = ref<Record<string, string>>({})
let pTimer: any = null
watch(pq, (q) => {
  clearTimeout(pTimer)
  pTimer = setTimeout(async () => {
    try { pOpts.value = (await $fetch<any>('/api/precons', { query: { q } })).items } catch { pOpts.value = [] }
  }, 250)
})
const setPrecon = (file: string | null) => act(() => adminCall(`/api/admin/decks/${id.value}`, { method: 'PATCH', body: { precon: file } }),
  file ? 'Precon guardado. La lista oficial se baja con «Actualizar análisis» o el job diario.' : 'Ya no se compara con un precon')
function pickPrecon() {
  const o = pOpts.value.find(x => `${x.name} (${x.code ?? ''})` === pq.value || x.name === pq.value)
  if (o) setPrecon(o.file)
  else err.value = 'Elige un precon de la lista'
}
const putBack = (card: string) => {
  const out = pBack.value[card]
  if (!out) { err.value = 'Elige qué carta sale'; return }
  act(() => adminCall(`/api/admin/decks/${id.value}/swap`, { body: { add: card, remove: out, src: 'precon' } }), `${card} volvió al mazo`)
}
const setFeatured = (featured: boolean) => act(() => adminCall(`/api/admin/decks/${id.value}`, { method: 'PATCH', body: { featured } }), featured ? 'Destacado en Inicio' : 'Ya no se destaca en Inicio')
const setTier = (tier: string) => act(() => adminCall(`/api/admin/decks/${id.value}`, { method: 'PATCH', body: { tier } }), 'Nivel actualizado')
// Objetivo del mazo
const ROLES = [['prioridad', 'Prioridad'], ['proyecto', 'Proyecto'], ['donante', 'Donante'], ['intocable', 'Intocable']] as const
const ROLE_HELP: Record<string, string> = {
  prioridad: 'Recibe primero (peso ×3).', proyecto: 'Recibe con peso ×2 y defiende sus cartas.',
  donante: 'Cede sus cartas fácil (casi no se defiende).', intocable: 'No cede cartas.',
}
const patchDeck = (body: any, ok: string) => act(() => adminCall(`/api/admin/decks/${id.value}`, { method: 'PATCH', body }), ok)
const maxUsdIn = ref<string>('')
watch(() => (data.value?.deck as any)?.maxUsd, (v) => { maxUsdIn.value = v ? String(v) : '' }, { immediate: true })
const setPlaysAs = (v: string) => act(() => adminCall(`/api/admin/decks/${id.value}`, { method: 'PATCH', body: { bracketOverride: v ? Number(v) : null } }), 'Guardado. Las sugerencias lo usan desde el próximo job.')
const note = ref('')
const addNote = () => act(async () => { await adminCall('/api/admin/journal', { body: { deckId: Number(id.value), body: note.value } }); note.value = '' }, 'Nota guardada')
const delNote = (nid: number) => act(() => adminCall(`/api/admin/journal/${nid}`, { method: 'DELETE' }))
// Editar cartas desde la pestaña Cartas: agregar (con autocompletar de Scryfall) o sacar de a una
const newCard = ref(''), newReason = ref(''), suggestNames = ref<string[]>([]), confirmOut = ref<string | null>(null)
let acTimer: any
// Sugerencias: primero cartas de la colección (sueltas o en otros mazos), después Scryfall
const ownHits = ref<any[]>([])
watch(newCard, (q) => {
  clearTimeout(acTimer)
  if (q.trim().length < 2) { suggestNames.value = []; ownHits.value = []; return }
  acTimer = setTimeout(async () => {
    const [own, sf] = await Promise.all([
      $fetch<any>('/api/cards/find', { query: { q } }).then(r => [...(r.results ?? []), ...(r.other ?? [])]).catch(() => []),
      q.trim().length >= 3 ? $fetch<any>('https://api.scryfall.com/cards/autocomplete', { query: { q } }).then(r => r.data ?? []).catch(() => []) : Promise.resolve([]),
    ])
    ownHits.value = own.filter((r: any) => r.name !== newCard.value).slice(0, 6)
    suggestNames.value = [...new Set([...own.map((r: any) => r.name), ...sf])].slice(0, 10)
  }, 200)
})
const ownWhere = (r: any) => (r.owned === false ? 'no la tienes'
  : [r.free ? `${r.free} libre${r.free > 1 ? 's' : ''}` : '', ...r.decks.map((d: any) => d.name.split(',')[0])].filter(Boolean).join(' · '))
const addCard = async () => {
  let r: any
  await act(async () => {
    r = await adminCall(`/api/admin/decks/${id.value}/cards`, { body: { add: newCard.value, reason: newReason.value } })
    newCard.value = ''; newReason.value = ''
  }, 'Carta agregada. Haz el mismo cambio en Moxfield.')
  if (r?.pendingData) msg.value = 'Carta agregada. Scryfall estaba ocupado: su imagen y datos se completan en el próximo análisis. Haz el mismo cambio en Moxfield.'
}
const removeCard = (name: string) => act(async () => {
  await adminCall(`/api/admin/decks/${id.value}/cards`, { body: { remove: name } }); confirmOut.value = null
}, 'Carta sacada. Haz el mismo cambio en Moxfield.')
// Tus elecciones propias
const PICK_FILTERS = [{ key: 'sin_razon', label: 'Sin razón clara' }, { key: 'justificada', label: 'Se justifican' }, { key: 'propia', label: 'Elegidas a propósito' }, { key: 'todas', label: 'Todas' }]
const VERDICT: Record<string, string> = { sin_razon: 'Sin razón clara · candidata a salir', justificada: 'Se justifica', propia: 'Elegida a propósito' }
const pickFilter = ref('sin_razon')
const pickCount = (k: string) => (data.value?.picks?.cards ?? []).filter((c: any) => k === 'todas' || c.verdict === k).length
const shownPicks = computed(() => (data.value?.picks?.cards ?? []).filter((c: any) => pickFilter.value === 'todas' || c.verdict === pickFilter.value))
const keepOpen = ref<string | null>(null), keepReason = ref('')
const setKeep = (card: string, keep: boolean) => act(async () => {
  await adminCall(`/api/admin/decks/${id.value}/keep`, { body: { card, keep, reason: keepReason.value } }); keepOpen.value = null
}, keep ? 'Marcada: ya no se propone sacarla (desde el próximo análisis en sugerencias y recortes).' : 'Marca quitada')
// Carta en grande (modal): se puede pasar a la anterior o siguiente de la misma vista
// Cambios de maná (Avisos)
const PIP: Record<string, string> = { W: '#D9A400', U: '#1F3BFF', B: '#6A2FD6', R: '#FF4A1C', G: '#2FA52A' }
const tierDot = (t: number | null) => (t == null ? '◆' : t === 1 ? '●' : t === 4 ? '○' : '◐')
const tierColor = (t: number | null) => (t === 4 ? 'var(--wn)' : t === 3 ? '#C98A00' : t == null ? 'var(--ink)' : 'var(--gd)')
const after = (col: string) => (data.value as any)?.manaPlan?.after?.colors?.[col] ?? 0
const landsAfter = computed(() => (data.value as any)?.manaPlan?.after?.lands ?? 0)
const cardImg = (c: any) => (c.oracleId ? `/img/small/${c.oracleId}` : basicImg(c.name))
const manaModalList = ref<any[]>([]), manaModalIdx = ref(-1)
function openMana(c: any) {
  const all = ((data.value as any)?.manaPlan?.groups ?? []).flatMap((g: any) => g.swaps.flatMap((s: any) => [s.in, s.out]))
    .map((x: any) => ({ ...x, img: x.oracleId ? null : basicImg(x.name)?.replace('/img/p/normal/', '/img/p/large/') }))
  manaModalList.value = all; manaModalIdx.value = all.findIndex((x: any) => x.name === c.name)
}
// Perfil de estrategia (Estrategia → «Cómo funciona tu mazo»)
const prof = ref<any>({ mana: { on: false, ramp_equiv: 4, lands_less: 3 }, draw: { on: false, robo_less: 2 }, few_lands: false })
watch(() => (data.value as any)?.profile, (p) => { if (p) prof.value = JSON.parse(JSON.stringify({ mana: p.mana, draw: p.draw, few_lands: p.few_lands, mana_target: p.mana_target, mulligans: p.mulligans, roles: p.roles ?? {} })) }, { immediate: true })
const savingProf = ref(false), profMsg = ref('')
const roleChoice = (k: string | null) => (data.value as any)?.analysis.roles.find((r: any) => r.key === k)?.choice ?? null
async function saveChoice(k: string, c: { mode: 'none' | 'min', n?: number } | null) {
  const roles = { ...((data.value as any)?.profile?.roles ?? {}) }
  if (c) roles[k] = c; else delete roles[k]
  await act(() => adminCall(`/api/admin/decks/${id.value}/profile`, { body: { merge: true, roles } }), 'Elección guardada')
}
async function saveProfile() {
  savingProf.value = true; profMsg.value = ''
  try {
    await adminCall(`/api/admin/decks/${id.value}/profile`, { body: prof.value })
    await refresh()
    profMsg.value = 'Guardado. El análisis ya lo usa; las sugerencias se actualizan en el próximo análisis.'
  } catch (e: any) { profMsg.value = e?.data?.statusMessage ?? 'No se pudo guardar' } finally { savingProf.value = false }
}
const busySwap = ref('')
const applySwap = (s: any) => act(async () => {
  busySwap.value = s.in.name
  try {
    const r: any = await adminCall(`/api/admin/decks/${id.value}/swap`, { body: { add: s.in.name, remove: s.out.name, src: s.in.src } })
    msg.value = r.reminder
  } finally { busySwap.value = '' }
}, '')
const cardView = useCardView()
// Presupuesto: budget = todas las cartas bajo US$10 (precio CK, impresión no foil más barata)
const BUDGET_USD = 10
const budget = computed(() => {
  const cards = ((data.value as any)?.cards ?? []).filter((c: any) => !/^Basic Land/.test(c.type ?? '') && !['Plains', 'Island', 'Swamp', 'Mountain', 'Forest', 'Wastes'].includes(c.name))
  const over = cards.filter((c: any) => (c.usd ?? 0) > BUDGET_USD).sort((a: any, b: any) => b.usd - a.usd)
  return { over, overUsd: over.reduce((a: number, c: any) => a + c.usd * (c.quantity ?? 1), 0), missing: cards.filter((c: any) => c.usd == null).length }
})
const modalList = ref<any[]>([]), modalIdx = ref(-1), modalSolo = ref<any>(null)
const galleryFlat = computed(() => groups.value.filter(g => g.key !== 'Basic').flatMap(g => g.cards))
function openCard(c: any, list: any[]) {
  const i = list.indexOf(c)
  if (i >= 0) { modalList.value = list; modalIdx.value = i; modalSolo.value = null } else { modalSolo.value = c; modalIdx.value = -1 }
}
const modalCard = computed(() => modalSolo.value ?? (modalIdx.value >= 0 ? modalList.value[modalIdx.value] : null))
function closeCard() { modalIdx.value = -1; modalSolo.value = null }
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
const planTab = ref('')
const planOpen = ref<string | null>(null)
const planTabs = computed(() => [
  ...removeLists.value.map(([k, list]: any) => ({ key: 'r-' + k, label: `Sacar · ${LIST_LABEL[k] ?? k}`, list, remove: true })),
  ...addLists.value.map(([k, list]: any) => ({ key: 'a-' + k, label: LIST_LABEL[k] ?? k, list, remove: false })),
])
const activePlanTab = computed(() => planTabs.value.find(t => t.key === planTab.value) ?? planTabs.value[0] ?? null)
const removeLists = computed(() => Object.entries<any>(plan.value?.remove ?? {}).filter(([, l]) => l.length))
const addLists = computed(() => Object.entries<any>(plan.value?.add ?? {}).filter(([, l]) => l.length))

const maxRole = computed(() => Math.max(1, ...(data.value?.analysis.roles ?? []).map((r: any) => Math.max(r.have, r.avg ?? 0, r.hi ?? 0))))
const maxCurve = computed(() => Math.max(1, ...(data.value?.analysis.curve.buckets ?? [1])))
const view = useCookie<'galeria' | 'lista'>('vista_cartas', { default: () => 'galeria' })
const TYPE_ORDER = ['Commander', 'Creature', 'Planeswalker', 'Instant', 'Sorcery', 'Artifact', 'Enchantment', 'Battle', 'Land', 'Basic']
const TYPE_LABEL: Record<string, string> = { Commander: 'Comandante', Creature: 'Criaturas', Planeswalker: 'Planeswalkers', Instant: 'Instantáneos', Sorcery: 'Conjuros', Artifact: 'Artefactos', Enchantment: 'Encantamientos', Battle: 'Batallas', Land: 'Tierras', Basic: 'Tierras básicas', Other: 'Otras' }
const groups = computed(() => {
  const g: Record<string, any[]> = {}
  for (const c of data.value?.cards ?? []) {
    const key = c.section === 'commander' ? 'Commander' : BASIC_NAMES.includes(c.name) ? 'Basic' : TYPE_ORDER.find(t => (c.type ?? '').split('—')[0]!.includes(t)) ?? 'Other'
    ;(g[key] ??= []).push(c)
  }
  return [...TYPE_ORDER, 'Other'].filter(k => g[k]?.length).map(k => ({ key: k, label: TYPE_LABEL[k], cards: g[k]!.sort((a, b) => (a.cmc ?? 0) - (b.cmc ?? 0) || a.name.localeCompare(b.name)), count: g[k]!.reduce((a, c) => a + c.quantity, 0) }))
})
const colors = computed(() => deckColors(data.value?.deck.identity))
// Tierras básicas: arte completo de la edición del comandante; se suman o restan de a una
const BASIC_BY_COLOR: Record<string, string> = { W: 'Plains', U: 'Island', B: 'Swamp', R: 'Mountain', G: 'Forest' }
const BASIC_NAMES = ['Plains', 'Island', 'Swamp', 'Mountain', 'Forest', 'Wastes', 'Snow-Covered Plains', 'Snow-Covered Island', 'Snow-Covered Swamp', 'Snow-Covered Mountain', 'Snow-Covered Forest']
const basicImg = (name: string) => (data.value as any)?.basics?.[name]?.img ?? null
const basicRows = computed(() => {
  const qty = new Map<string, number>()
  for (const c of data.value?.cards ?? []) if (BASIC_NAMES.includes(c.name)) qty.set(c.name, (qty.get(c.name) ?? 0) + c.quantity)
  for (const col of (data.value?.deck.identity ?? '').split('')) if (BASIC_BY_COLOR[col] && !qty.has(BASIC_BY_COLOR[col])) qty.set(BASIC_BY_COLOR[col], 0)
  return [...qty].map(([name, quantity]) => ({ name, quantity }))
})
const basicBusy = ref(false)
async function stepBasic(name: string, d: 1 | -1) {
  basicBusy.value = true
  await act(() => adminCall(`/api/admin/decks/${id.value}/cards`, { body: d > 0 ? { add: name } : { remove: name } }), `${d > 0 ? '+1' : '−1'} ${name}`)
  basicBusy.value = false
}
const heroBg = computed(() => data.value?.deck.commanderOid ? `url(/img/art_crop/${data.value.deck.commanderOid}), ${colors.value.art}` : colors.value.art)
const ROLE_WHAT: Record<string, string> = { ramp: 'acelerar el maná', robo: 'robar más cartas', removal: 'sacar una amenaza', wipes: 'limpiar la mesa', proteccion: 'proteger lo propio', tutores: 'buscar una carta', counters: 'anular un hechizo' }
function verdict(r: any) {
  if (r.choice?.mode === 'none') return { text: r.have ? `${r.have} · no lo juega` : 'No lo juega', short: false, none: true }
  // Con rango (mazo promedio general + estrategias de EDHREC): bajo el mínimo = te faltan; sobre el máximo = sobran.
  if (r.rangeSources >= 2 && r.hi > 0) {
    if (r.have < r.lo) return { text: `Faltan ${r.lo - r.have}`, short: true, none: false }
    if (r.have > r.hi) return { text: `+${r.have - r.hi} sobre el rango`, short: false, none: false }
    return { text: 'Dentro del rango', short: false, none: false }
  }
  if (r.avg == null) return { text: `${r.have} · sin promedio`, short: false, none: true }
  const diff = r.have - r.avg
  if (r.avg === 0) return { text: r.have ? `${r.have} · no es común` : 'No se usa', short: false, none: true }
  if (diff < 0) return { text: `Faltan ${-diff}`, short: true, none: false }
  if (diff === 0) return { text: 'Justo lo normal', short: false, none: false }
  return { text: `+${diff} sobre lo normal`, short: false, none: false }
}

// Probabilidades (exactas)
const library = computed(() => Math.max(1, (data.value?.deck.total ?? 100) - (data.value?.deck.commanders.length ?? 1)))
const pct = (p: number) => `${Math.round(p * 100)}%`
const mbMax = computed(() => Math.max(40, ...(data.value?.analysis.manaBase.colors ?? []).map((c: any) => Math.max(c.need ?? 0, c.sources + c.rocks) + 2)))
const landMax = computed(() => Math.max(45, (data.value?.analysis.manaBase.suggestedLands ?? 0) + 5, (data.value?.analysis.manaBase.lands ?? 0) + 2))
function mbVerdict(c: any) {
  const have = c.sources + c.rocks
  if (!c.need || have >= c.need) return { text: 'OK', color: colors.value.accent }
  if (c.onTime != null && c.onTime >= (data.value as any)?.analysis.manaBase.target) return { text: 'OK', color: colors.value.accent }
  if (c.need - have <= 6) return { text: `Faltan ${c.need - have} fuentes`, color: 'var(--wn)' }
  return { text: `${(c.card ?? '').split(',')[0]} se atrasa`, color: 'var(--ink)' }
}
const landsText = computed(() => {
  const m = data.value?.analysis.manaBase
  if (!m) return ''
  if (m.fewLands) return 'Pocas tierras a propósito'
  const d = m.lands - m.suggestedLands
  return Math.abs(d) <= 1 ? 'OK' : d < 0 ? `Suma ${-d - 1} tierra${-d - 1 > 1 ? 's' : ''}` : `Sobran ${d - 1} tierra${d - 1 > 1 ? 's' : ''}`
})
const landsOk = computed(() => { const m = data.value?.analysis.manaBase; return m ? m.fewLands || Math.abs(m.lands - m.suggestedLands) <= 1 : true })
const probRows = computed(() => {
  const d = data.value
  if (!d) return []
  const rows: { label: string, hand: string, t4: string }[] = []
  const lands = d.analysis.manaBase.lands
  rows.push({ label: `3 o más tierras (de ${lands})`, hand: pct(probAtLeast(library.value, lands, 7, 3)), t4: '—' })
  const ramp = d.analysis.roles.find((r: any) => r.key === 'ramp')
  if (ramp?.split?.a) rows.push({ label: `Un ramp barato (≤2) (de ${ramp.split.a})`, hand: pct(probAtLeast(library.value, ramp.split.a, 7)), t4: pct(probAtLeast(library.value, ramp.split.a, 11)) })
  for (const r of d.analysis.roles) {
    if (!r.have || r.key === 'counters') continue
    rows.push({ label: `Una carta de ${r.label.toLowerCase()} (de ${r.have})`, hand: pct(probAtLeast(library.value, r.have, 7)), t4: pct(probAtLeast(library.value, r.have, 11)) })
  }
  return rows
})
const pick = ref<string[]>([])
const pickInput = ref('')
function addPick() {
  const v = pickInput.value.trim()
  if (v && data.value?.cards.some((c: any) => c.name === v) && !pick.value.includes(v)) pick.value = [...pick.value, v]
  pickInput.value = ''
}

// Partidas
const gameForm = reactive({ playedOn: new Date().toISOString().slice(0, 10), players: 4, place: null as number | null, turn: null as number | null, how: '', note: '', cards: '', lacked: [] as string[], feedback: false })
const LACK = [['color', 'Me faltó un color'], ['tierras', 'Faltaron tierras'], ['sobraron_tierras', 'Sobraron tierras'], ['ramp', 'Faltó ramp'], ['robo', 'Faltó robo'],
  ['removal', 'Faltó removal'], ['wipes', 'Faltó barremesas'], ['proteccion', 'Faltó protección'], ['criaturas', 'Faltaron criaturas'], ['ganar', 'Faltó cómo cerrar']] as const
const LACK_LABEL: Record<string, string> = Object.fromEntries(LACK)
function toggleLack(k: string) { const i = gameForm.lacked.indexOf(k); if (i >= 0) gameForm.lacked.splice(i, 1); else gameForm.lacked.push(k); gameForm.feedback = true }
// Funciones: cuántas veces faltó en las partidas anotadas
const LACK_ROLE: Record<string, string> = { ramp: 'ramp', robo: 'robo', removal: 'removal', wipes: 'wipes', proteccion: 'proteccion' }
function lackedIn(roleKey: string) {
  const g = (data.value as any)?.games
  if (!g?.withFeedback) return null
  const k = Object.entries(LACK_ROLE).find(([, v]) => v === roleKey)?.[0]
  return k ? { n: g.lacked?.[k] ?? 0, of: g.withFeedback } : null
}
const saveGame = () => {
  if (!canEdit.value) return askEdit()
  return act(async () => {
    await adminCall('/api/admin/games', { body: { deckId: Number(id.value), ...gameForm, cards: gameForm.cards.split(/[,\n]/).map(x => x.trim()).filter(Boolean) } })
    Object.assign(gameForm, { place: null, turn: null, how: '', note: '', cards: '', lacked: [], feedback: false })
  }, 'Partida anotada.')
}
const delGame = (gid: number) => act(() => adminCall(`/api/admin/games/${gid}`, { method: 'DELETE' }), 'Partida borrada.')

// Combos: agrupados (ya en el mazo / a una carta), con pasos y requisitos al desplegar
const showAllCombos = reactive<Record<string, boolean>>({})
const comboGroups = computed(() => (['incluido', 'casi'] as const).map((kind) => {
  const items = (data.value?.combos ?? []).filter((c: any) => c.kind === kind)
  return { kind, label: kind === 'incluido' ? 'Ya en el mazo' : 'A una carta', items, shown: showAllCombos[kind] ? items : items.slice(0, 6) }
}))
const ZONES: Record<string, string> = { B: 'en el campo', H: 'en la mano', G: 'en el cementerio', L: 'en la biblioteca', E: 'en el exilio', C: 'en la zona de mando' }
const zonesEs = (z: string[]) => (z.length ? z.map(x => ZONES[x] ?? x).join(' o ') : 'en cualquier zona')
const PRODUCE: Record<string, string> = {
  'Infinite damage': 'daño infinito', 'Infinite lifegain': 'vida infinita', 'Infinite lifegain triggers': 'disparos de ganar vida infinitos',
  'Infinite colored mana': 'maná de color infinito', 'Infinite mana': 'maná infinito', 'Infinite card draw': 'robo infinito',
  'Infinite ETB': 'entradas al campo infinitas', 'Infinite LTB': 'salidas del campo infinitas', 'Infinite storm count': 'tormenta infinita',
  'Infinite death triggers': 'muertes infinitas', 'Infinite sacrifice triggers': 'sacrificios infinitos', 'Infinite mill': 'molienda infinita',
  'Infinite lifeloss': 'pérdida de vida infinita', 'Win the game': 'ganas la partida', 'Infinite turns': 'turnos infinitos',
  'Infinite magnitude': 'magnitud infinita', 'Infinite tokens': 'fichas infinitas', 'Infinite creature tokens': 'fichas de criatura infinitas',
}
const produceEs = (p: string) => p.split(', ').map(x => PRODUCE[x] ?? x).join(', ')

const roleSub = (r: any) => (r.split ? `${r.split.a} ${r.split.aLabel} · ${r.split.b} ${r.split.bLabel}` : ROLE_WHAT[r.key])
function verdictShort(r: any) {
  const t = verdict(r).text
  return t.replace(' sobre el rango', ' sobre').replace('Dentro del rango', 'En rango').replace(' sobre lo normal', ' sobre')
}
// Celular: distribución propia (tarjetas y panel desde abajo)
const isMobile = ref(false)
onMounted(() => {
  const mq = window.matchMedia('(max-width: 700px)')
  const set = () => { isMobile.value = mq.matches }
  set(); mq.addEventListener('change', set)
})

// Función abierta en la tabla (muestra opciones para esa función)
const openRole = ref<string | null>(null)
const toggleRole = (k: string) => { openRole.value = openRole.value === k ? null : k }

// Tamaño del mazo: siempre una línea en Avisos, con las cartas para sacar desplegables
const size = computed(() => {
  const t = data.value?.deck.total ?? 100
  return t === 100 ? { text: '100 cartas', ok: true } : t > 100 ? { text: `${t} cartas · sobran ${t - 100}`, ok: false } : { text: `${t} cartas · faltan ${100 - t}`, ok: false }
})

// Estrategia
const chosenThemes = computed(() => data.value?.themes.chosen ?? [])
const draftThemes = ref<string[]>([])
const draftNote = ref('')
const showAllThemes = ref(false)
watch(() => data.value?.themes, (t) => { draftThemes.value = (t?.chosen ?? []).map((c: any) => c.theme) }, { immediate: true })
watch(() => data.value?.deck.strategyNote, (n) => { draftNote.value = n ?? '' }, { immediate: true })
const themeRows = computed(() => {
  const list = data.value?.themes.list ?? []
  // Primero las que más cartas características comparten con tu mazo (un % sobre pocas cartas engaña)
  const withMatch = list.filter((t: any) => t.match != null || t.chosen).sort((a: any, b: any) => (b.have ?? -1) - (a.have ?? -1) || (b.match ?? 0) - (a.match ?? 0))
  const rest = list.filter((t: any) => t.match == null && !t.chosen)
  return showAllThemes.value ? [...withMatch, ...rest] : withMatch.length ? withMatch : rest.slice(0, 12)
})
const hiddenThemes = computed(() => (data.value?.themes.list.length ?? 0) - themeRows.value.length)
function toggleTheme(t: string) {
  draftThemes.value = draftThemes.value.includes(t) ? draftThemes.value.filter(x => x !== t) : [...draftThemes.value, t]
}
const saveStrategy = () => {
  if (!canEdit.value) return askEdit()
  return act(() => adminCall(`/api/admin/decks/${id.value}`, { method: 'PATCH', body: { themes: draftThemes.value, strategyNote: draftNote.value } }),
    'Estrategia guardada. Si se eligió una nueva, sus datos llegan con la próxima actualización diaria.')
}
const where = (c: any) => [...(c.in_decks?.length ? [`en ${c.in_decks.map((d: string) => d.split(',')[0]).join(', ')}`] : []), ...(c.free ? [`${c.free} libre(s)`] : [])].join(' · ')
</script>

<template>
  <div v-if="data" class="tri" :style="{ '--d-accent': colors.hex, '--d-soft': colors.soft }">
    <aside class="side">
      <NuxtLink to="/" class="back code">← Mazos</NuxtLink>
      <div class="sart" :style="{ backgroundImage: heroBg }" />
      <p class="code" :style="{ color: colors.accent }">{{ deckCode(data.deck) }} / {{ TIER_LABEL[data.deck.tier] }}</p>
      <h1 class="dname">{{ data.deck.name }}</h1>
      <NuxtLink :to="{ query: { tab: 'estrategia' } }" class="strat" replace>
        <span class="code muted">Estrategia</span>
        <span v-if="chosenThemes.length" class="code" :style="{ color: colors.accent }">{{ chosenThemes.map((t: any) => t.name).join(' + ') }}</span>
        <span v-else class="code muted">Sin elegir · elegir ▸</span>
        <span v-if="data.deck.strategyNote" class="small snote">«{{ data.deck.strategyNote }}»</span>
      </NuxtLink>
      <table class="spec">
        <tbody>
          <tr><td class="code muted">Cartas</td><td class="num big" :style="{ color: data.deck.total !== 100 ? 'var(--wn)' : undefined }">{{ data.deck.total }}</td></tr>
          <tr><td class="code muted">Bracket oficial</td><td class="num big">B{{ official ?? '—' }}</td></tr>
          <tr><td class="code muted">Valor</td><td class="num big">{{ fmtClp(data.deck.clp) }}</td></tr>
          <tr><td class="code muted">Actualizado</td><td class="num">{{ fmtDate(data.deck.updatedAt) }}</td></tr>
        </tbody>
      </table>
      <div class="between" style="align-items: center"><NuxtLink v-if="!readOnly" :to="`/mazos/${id}/actualizar`" class="btn soft">Actualizar lista</NuxtLink><span class="barcode" aria-hidden="true" /></div>
      <AnalyzeButton style="margin-top: 12px" />
    </aside>

  <main class="wrap tri-main">
    <!-- Celular: ficha compacta (banner + 4 datos) -->
    <header class="mhead">
      <div class="mban" :style="{ backgroundImage: heroBg, borderTopColor: colors.hex }">
        <NuxtLink to="/" class="code mback">← Mazos</NuxtLink>
        <NuxtLink v-if="!readOnly" :to="`/mazos/${id}/actualizar`" class="code mupd">Actualizar</NuxtLink>
        <div class="mtitle">
          <p class="code">{{ deckCode(data.deck) }} / {{ TIER_LABEL[data.deck.tier] }}</p>
          <p class="h mname">{{ data.deck.name.split(',')[0] }}</p>
        </div>
      </div>
      <div class="mstats">
        <div><span class="code muted">Cartas</span><b class="num" :style="{ color: data.deck.total !== 100 ? 'var(--wn)' : undefined }">{{ data.deck.total }}{{ data.deck.total === 100 ? ' ✓' : '' }}</b></div>
        <div><span class="code muted">Bracket</span><b class="num">B{{ official ?? '—' }}</b></div>
        <div><span class="code muted">Valor</span><b class="num">{{ fmtClp(data.deck.clp) }}</b></div>
        <NuxtLink :to="{ query: { tab: 'estrategia' } }" replace><span class="code muted">Estrategia</span><b class="code" :style="{ color: chosenThemes.length ? colors.accent : 'var(--mu)', fontSize: '12px' }">{{ chosenThemes.length ? chosenThemes.map((t: any) => t.name).join(' + ') : 'Elegir ›' }}</b></NuxtLink>
      </div>
      <AnalyzeButton class="manb" />
    </header>
    <p v-if="readOnly" class="note">Mazo de <b>{{ (data.deck as any).owner?.name }}</b> · solo lectura</p>
    <div v-if="canEdit" class="row">
      <label class="field inline">Rol
        <select :value="(data.deck as any).role" @change="patchDeck({ role: ($event.target as HTMLSelectElement).value }, 'Rol actualizado')">
          <option v-for="[k, l] in ROLES" :key="k" :value="k">{{ l }}</option>
        </select>
      </label>
      <label class="field inline">Bracket meta
        <select :value="(data.deck as any).targetBracket ?? ''" @change="patchDeck({ targetBracket: Number(($event.target as HTMLSelectElement).value) || null }, 'Bracket meta actualizado')">
          <option value="">—</option><option v-for="b in BRACKETS" :key="b.n" :value="b.n">B{{ b.n }} · {{ b.name }}</option>
        </select>
      </label>
      <form class="field inline" @submit.prevent="patchDeck({ maxUsd: Number(maxUsdIn) || null }, maxUsdIn ? `Tope: US$${maxUsdIn} por carta` : 'Sin tope de precio')">
        <span>Tope por carta US$</span>
        <input v-model="maxUsdIn" inputmode="decimal" placeholder="sin tope" aria-label="Tope de precio por carta en dólares" style="width: 90px" @blur="Number(maxUsdIn || 0) !== Number((data.deck as any).maxUsd || 0) && patchDeck({ maxUsd: Number(maxUsdIn) || null }, maxUsdIn ? `Tope: US$${maxUsdIn} por carta` : 'Sin tope de precio')">
      </form>
      <label class="row small" style="gap: 8px; cursor: pointer"><input type="checkbox" :checked="(data.deck as any).featured" @change="setFeatured(($event.target as HTMLInputElement).checked)"> Destacado en Inicio</label>
      <span class="row small" style="gap: 10px; margin-left: auto">
        <button v-if="!confirmDel" type="button" class="btn link code" style="color: var(--wn)" @click="confirmDel = true">Eliminar mazo</button>
        <template v-else>
          <span>¿Eliminar «{{ (data.deck as any).name }}» con todo su historial? Sus cartas quedan libres.</span>
          <button type="button" class="btn code" style="background: var(--wn); color: #fff" @click="deleteDeck">Sí, eliminar</button>
          <button type="button" class="btn link code" @click="confirmDel = false">Cancelar</button>
        </template>
      </span>
    </div>
    <p v-if="canEdit" class="small muted" style="margin-top: -4px">{{ ROLE_HELP[(data.deck as any).role] }}<template v-if="(data.deck as any).targetBracket"> Las sugerencias respetan B{{ (data.deck as any).targetBracket }}.</template><template v-if="(data.deck as any).maxUsd"> Solo se sugieren cartas de hasta US${{ (data.deck as any).maxUsd }}.</template></p>
    <p v-if="(data.deck as any).overBudget?.length" class="note err" role="alert">Sobre el tope de US${{ (data.deck as any).maxUsd }}: <template v-for="(c, i) in (data.deck as any).overBudget" :key="c.name"><CardLink :name="c.name">{{ c.name }}</CardLink> (US${{ c.usd?.toFixed(2) }}){{ i < (data.deck as any).overBudget.length - 1 ? ', ' : '' }}</template></p>
    <p v-if="msg" class="note ok" role="status">{{ msg }}</p>
    <p v-if="err" class="note err" role="alert">{{ err }}</p>


    <nav class="ptabs" aria-label="Secciones del mazo">
      <NuxtLink v-for="[k, l] in TABS" :key="k" :to="{ query: { tab: k } }" :class="{ on: tab === k }" replace>{{ l }}</NuxtLink>
    </nav>

    <!-- Análisis -->
    <template v-if="tab === 'analisis'">

      <div class="grid three">
        <section class="card wide">
          <div class="between"><h2>Funciones</h2><span class="code muted">{{ data.edhrec ? `vs ${data.edhrec.numDecks.toLocaleString('es-CL')} mazos · EDHREC` : 'EDHREC aún sin datos' }}</span></div>
          <div class="legend">
            <span><i class="lg-have" /> <span class="code">Cartas del mazo</span></span>
            <span><i class="lg-box" /> <span class="code">Rango normal</span></span>
            <span><i class="lg-typ" /> <span class="code">Lo típico</span></span>
            <span><i class="lg-low" /> <span class="code">Bajo el rango</span></span>
          </div>
          <p v-if="(data.analysis as any).preconAdj" class="note small" style="margin: 6px 0 0">Corregido por precon: ~{{ (data.analysis as any).preconAdj.share }} % de los mazos de EDHREC con este comandante son el precon «{{ (data.analysis as any).preconAdj.name }}» casi igual. Esa parte se saca del rango y de lo típico, para no comparar el mazo con copias del precon.</p>
          <div class="scroll fdesk"><table class="ftable">
            <thead><tr><th class="w-i" /><th>Tarea</th><th>En el mazo</th><th>Comparado con lo normal</th><th>Rango · típico</th><th>Veredicto</th></tr></thead>
            <tbody>
              <template v-for="r in data.analysis.roles" :key="r.key">
              <tr class="frow" :class="{ open: openRole === r.key }" tabindex="0" role="button" :aria-expanded="openRole === r.key" @click="toggleRole(r.key)" @keydown.enter.prevent="toggleRole(r.key)" @keydown.space.prevent="toggleRole(r.key)">
                <td><PixelIcon :name="r.key" /></td>
                <td class="nowrap"><b>{{ r.label }}</b><span class="small muted fwhat">{{ roleSub(r) }}</span><span v-if="r.choice" class="small fwhat" :style="{ color: colors.accent }">{{ r.choice.mode === 'none' ? 'elección: no se juega' : `elección: mínimo ${r.choice.n}` }}</span><span v-if="lackedIn(r.key)?.n" class="small fwhat" style="color: var(--wn)">faltó en {{ lackedIn(r.key)!.n }} de {{ lackedIn(r.key)!.of }} partidas</span><span v-if="r.engine" class="small fwhat" :style="{ color: colors.accent }">{{ r.engine.n ? `incluye +${r.engine.n} por el motor` : r.engine.label }}</span></td>
                <td class="num fnum">{{ r.have }}<span class="muted">/{{ r.avg ?? '—' }}</span></td>
                <td class="fbarcell"><RoleBar :r="r" :max="maxRole" :color="verdict(r).short ? 'var(--wn)' : 'var(--d-accent)'" /></td>
                <td class="num small rng"><template v-if="r.rangeSources >= 2"><span class="muted">{{ r.lo }}–{{ r.hi }}</span> · {{ r.avg ?? '—' }}</template><template v-else>{{ r.avg ?? '—' }}</template><span v-if="(data.analysis as any).preconAdj" class="small muted fwhat">precon {{ (data.analysis as any).preconAdj.counts[r.key] ?? 0 }} · sin corregir {{ (data.analysis as any).preconAdj.raw[r.key] ?? '—' }}</span></td>
                <td class="code nowrap" :style="{ color: verdict(r).short ? 'var(--wn)' : verdict(r).none ? 'var(--mu)' : colors.accent }">{{ verdict(r).text }} <span class="chev">{{ openRole === r.key ? '▾' : '›' }}</span></td>
              </tr>
              <tr v-if="openRole === r.key && !isMobile" class="fopen">
 <td colspan="6"><div v-if="canEdit" class="rchoice small"><b class="code">Elección del mazo</b>
                  <span class="seg"><button type="button" :class="{ on: !r.choice }" @click="saveChoice(r.key, null)">Rango normal</button><button type="button" :class="{ on: r.choice?.mode === 'none' }" @click="saveChoice(r.key, { mode: 'none' })">No lo juego</button><button type="button" :class="{ on: r.choice?.mode === 'min' }" @click="saveChoice(r.key, { mode: 'min', n: r.choice?.n ?? Math.max(0, (r.lo ?? 1) - 1) })">Mínimo propio</button></span>
                  <label v-if="r.choice?.mode === 'min'">mínimo <input type="number" min="0" max="30" :value="r.choice.n" style="width: 60px" @change="saveChoice(r.key, { mode: 'min', n: Number(($event.target as HTMLInputElement).value) })"></label></div>
                  <RoleOptions :deck-id="id" :role="r.key" :label="r.label" :commander="data.deck.commanders[0] ?? data.deck.name" :can-edit="canEdit" /></td>
              </tr>
              </template>
            </tbody>
          </table></div>
          <!-- Celular: cada función como tarjeta -->
          <div class="fcards">
            <button v-for="r in data.analysis.roles" :key="r.key" type="button" class="fcard" @click="toggleRole(r.key)">
              <span class="fchead"><PixelIcon :name="r.key" :size="18" /><b>{{ r.label }}</b><span class="tag" :style="{ color: verdict(r).short ? 'var(--wn)' : verdict(r).none ? 'var(--mu)' : colors.accent }">{{ verdictShort(r) }}</span><span class="muted">›</span></span>
              <RoleBar :r="r" :max="maxRole" :color="verdict(r).short ? 'var(--wn)' : 'var(--d-accent)'" />
              <span v-if="r.engine" class="small" :style="{ color: colors.accent }">{{ r.engine.n ? `incluye +${r.engine.n} por el motor` : r.engine.label }}</span>
              <span class="fcfoot code"><span><b>{{ r.have }}</b> en el mazo<template v-if="r.rangeSources >= 2"> · rango {{ r.lo }}–{{ r.hi }}</template><template v-else-if="r.avg != null"> · típico {{ r.avg }}</template></span><span>{{ r.split ? roleSub(r) : '' }}</span></span>
            </button>
          </div>
          <p class="fnote small">
            <span><b class="code">Rango</b> <i>mín–máx de los mazos promedio de EDHREC</i></span>
            <span><b class="code">Típico</b> <i>el promedio general</i></span>
            <span style="color: var(--wn)"><b class="code">Naranjo</b> <i>bajo el rango</i></span>
            <span class="muted">¿Una función mal asignada? Corrígela en <NuxtLink :to="{ query: { tab: 'cartas' } }"><b>Cartas</b></NuxtLink></span>
          </p>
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
        </section>
        <section class="card">
          <div class="between" style="align-items: center"><h2>Base de maná</h2><InfoTip label="Cómo se calcula la base de maná">«A tiempo» es la probabilidad exacta de tener los símbolos de esa carta en su turno (su coste), haciendo mulligan (hasta {{ data.analysis.manaBase.mulligans }}) si la mano inicial no trae el color; no cuenta el ramp que busca tierras. La raya marca las fuentes necesarias para lograrlo el {{ Math.round(data.analysis.manaBase.target * 100) }} % de las veces (meta del mazo, se cambia en Estrategia). Fuentes = tierras que dan el color + cartas de coste 2 o menos que lo producen. Tierras sugeridas: fórmula de Frank Karsten para 99 cartas.</InfoTip></div>
          <div class="legend">
            <span><i class="lg-ink" /> <span class="code">En el mazo</span></span>
            <span><i class="lg-typ" /> <span class="code">Meta {{ Math.round(data.analysis.manaBase.target * 100) }} %</span></span>
            <span class="code muted small">con hasta {{ data.analysis.manaBase.mulligans }} mulligan{{ data.analysis.manaBase.mulligans === 1 ? '' : 's' }} · <NuxtLink :to="{ query: { tab: 'estrategia' } }" replace>cambiar</NuxtLink></span>
            <span v-if="data.games.withFeedback" class="code small" :style="{ color: data.games.lacked.color ? 'var(--wn)' : colors.accent }">partidas: faltó color en {{ data.games.lacked.color ?? 0 }} de {{ data.games.withFeedback }}</span>
          </div>
          <div v-for="c in data.analysis.manaBase.colors" :key="c.color" class="mb">
            <div class="between mbhead">
              <span class="row" style="gap: 8px"><ManaPips :identity="c.color" :size="14" /><b>{{ MANA[c.color] }}</b></span>
              <span class="num"><b class="big2">{{ c.sources + c.rocks }}</b><b v-if="after(c.color) > c.sources + c.rocks" class="aftn"> → {{ after(c.color) }}</b><span class="muted"> / {{ c.need || '—' }}</span></span>
            </div>
            <span class="bar mbg"><s v-if="after(c.color) > c.sources + c.rocks" class="aft" :style="{ width: Math.min(100, after(c.color) / mbMax * 100) + '%' }" /><i :style="{ width: Math.min(100, (c.sources + c.rocks) / mbMax * 100) + '%', background: mbVerdict(c).color }" /><em v-if="c.need" :style="{ left: `calc(${Math.min(100, c.need / mbMax * 100)}% - 1px)` }" /></span>
            <div class="between mbfoot">
              <span class="tag" :style="{ color: mbVerdict(c).color }">{{ mbVerdict(c).text }}<a v-if="after(c.color) > c.sources + c.rocks" href="#avisos-mana" class="mlink"> · ver cambios ↓</a></span>
              <span v-if="c.card" class="small muted row" style="gap: 6px">a tiempo <b class="num" :style="{ color: c.onTime >= data.analysis.manaBase.target ? colors.accent : c.onTime < data.analysis.manaBase.target - 0.15 ? 'var(--wn)' : 'var(--ink)' }">{{ pct(c.onTime) }}</b>
                <InfoTip :label="`Detalle de ${MANA[c.color]}`"><b>{{ c.card }}</b>: {{ c.pips }} símbolo{{ c.pips > 1 ? 's' : '' }} en turno {{ c.turn }}. Con {{ c.sources }} tierras{{ c.rocks ? ` y ${c.rocks} fuentes baratas` : '' }} sale a tiempo el {{ pct(c.onTime) }} de las veces (con mulligan); para la meta de {{ Math.round(data.analysis.manaBase.target * 100) }} % harían falta {{ c.need }} fuentes.</InfoTip>
              </span>
            </div>
          </div>
          <div class="mb">
            <div class="between mbhead"><b>Tierras</b><span class="num"><b class="big2">{{ data.analysis.manaBase.lands }}</b><span class="muted"> / {{ data.analysis.manaBase.suggestedLands - 1 }}–{{ data.analysis.manaBase.suggestedLands + 1 }}</span></span></div>
            <span class="bar mbg"><s v-if="landsAfter > data.analysis.manaBase.lands" class="aft" :style="{ width: Math.min(100, landsAfter / landMax * 100) + '%' }" /><i :style="{ width: Math.min(100, data.analysis.manaBase.lands / landMax * 100) + '%', background: landsOk ? 'var(--ink)' : 'var(--wn)' }" /><b class="rbox" :style="{ left: ((data.analysis.manaBase.suggestedLands - 1) / landMax * 100) + '%', width: (2 / landMax * 100) + '%' }" /></span>
            <div class="between mbfoot">
              <span class="tag" :style="{ color: landsOk ? colors.accent : 'var(--wn)' }">{{ landsText }}<a v-if="landsAfter > data.analysis.manaBase.lands" href="#avisos-mana" class="mlink"> · ver cambios ↓</a></span>
              <span class="small muted row" style="gap: 6px">Karsten <InfoTip label="Fórmula de tierras">Tierras sugeridas = 31,42 + 3,13 × coste medio ({{ fmtNum(data.analysis.manaBase.avgMv) }}) − 0,28 × cartas baratas de ramp o robo ({{ data.analysis.manaBase.cheap }}). Frank Karsten, para mazos de 99.<template v-if="data.analysis.manaBase.engine"> Da {{ data.analysis.manaBase.formulaLands }}; se restan {{ data.analysis.manaBase.engine.lands_less }} por el motor de maná ({{ data.analysis.manaBase.engine.label }}).</template></InfoTip></span>
            </div>
            <p v-if="data.analysis.manaBase.engine" class="small" :style="{ color: colors.accent, margin: '4px 0 0' }">Ajustado por el motor del mazo: −{{ data.analysis.manaBase.engine.lands_less }} tierras · <NuxtLink :to="{ query: { tab: 'estrategia' } }" replace>cambiar</NuxtLink></p>
          </div>
        </section>
        <section class="card">
          <h2>Probabilidades</h2>
          <div class="scroll"><table>
            <thead><tr><th>¿Qué tan seguido…</th><th class="r">Mano inicial</th><th class="r">Turno 4</th></tr></thead>
            <tbody>
              <tr v-for="p in probRows" :key="p.label"><td>{{ p.label }}</td><td class="num r">{{ p.hand }}</td><td class="num r">{{ p.t4 }}</td></tr>
              <tr v-if="pick.length"><td><b>Veo al menos 1 de:</b> {{ pick.join(', ') }}</td><td class="num r">{{ pct(probAtLeast(library, pick.length, 7)) }}</td><td class="num r">{{ pct(probAtLeast(library, pick.length, 11)) }}</td></tr>
            </tbody>
          </table></div>
          <div class="row">
            <input v-model="pickInput" list="deck-card-names" class="pick" placeholder="Elige cartas del mazo para calcular" aria-label="Carta para calcular" @change="addPick">
            <datalist id="deck-card-names"><option v-for="c in data.cards.filter((x: any) => x.section === 'main')" :key="c.name" :value="c.name" /></datalist>
            <button v-if="pick.length" type="button" class="btn link code" @click="pick = []">Limpiar</button>
          </div>
          <p class="small muted">Probabilidad exacta en {{ library }} cartas. Turno 4 = 11 cartas vistas (7 + 1 por turno; en mesa multijugador se roba desde el turno 1). Sin mulligan.</p>
        </section>
        <section class="card">
          <h2>Bracket oficial {{ official ?? '—' }}<template v-if="official"> · {{ bracketName(official) }}</template></h2>
          <p class="small muted">Solo cuenta los criterios oficiales; no mide la sinergia ni lo fuerte que rinde el mazo. Reglas al {{ BRACKET_RULES_AT }} · <NuxtLink to="/como-funciona#brackets">Ver reglas de las brackets ›</NuxtLink></p>
          <p v-if="(data.deck as any).targetBracket && official && official > (data.deck as any).targetBracket" class="note warn">Meta del mazo: B{{ (data.deck as any).targetBracket }} · {{ bracketName((data.deck as any).targetBracket) }}. Hoy queda en B{{ official }} por lo que se indica abajo.</p>
          <p v-if="!data.bracket" class="note warn">Se calcula en el próximo job diario.</p>
          <div v-for="c in data.bracket?.criteria ?? []" :key="c.key" class="line">
            <div class="between"><span>{{ c.label }}</span><b class="num" :style="{ color: c.count && c.key !== 'tutores' ? 'var(--wn)' : 'var(--gd)' }">{{ c.count }}</b></div>
            <span v-if="c.cards.length && !c.categories" class="small muted">{{ c.cards.join(', ') }}</span>
            <span v-else-if="c.cards.length" class="gcl">
              <span v-for="n in c.cards" :key="n" class="small"><b>{{ n }}</b> <span class="tag" :style="{ color: c.categories[n]?.startsWith('Maná rápido') ? 'var(--wn)' : undefined }">{{ c.categories[n] ?? '—' }}</span></span>
            </span>
          </div>
          <p v-for="r in data.bracket?.reasons ?? []" :key="r" class="small muted">· {{ r }}</p>
          <div class="line">
            <div class="between"><span>Sal del mazo <span class="small muted">(EDHREC, no cambia el bracket)</span></span><b class="num">{{ data.salt.counted ? fmtNum(data.salt.total) : '—' }}</b></div>
            <span v-if="data.salt.cards.length" class="small muted">{{ data.salt.cards.slice(0, 5).map((c: any) => `${c.name} ${fmtNum(c.salt)}`).join(' · ') }}</span>
            <span v-else class="small muted">Ninguna carta del mazo está en la lista de sal (o aún no se descarga).</span>
          </div>
        </section>
      </div>

      <section id="avisos" class="card avisos">
        <h2>Avisos</h2>
        <details v-if="data.cuts && !size.ok" class="aviso">
          <summary><span class="code" style="color: var(--wn)">{{ size.text }}</span><span class="code lnk">Ver cuáles sacar ▸</span></summary>
          <div class="stack" style="padding-top: 8px">
            <p class="small muted">La lista se respeta tal cual; esto es solo información. Son las que menos pierde el mazo al sacarlas: cuenta EDHREC (sin dato = neutro, no 0), la estrategia del mazo, si activan al comandante y cómo quedan las funciones. Las que marcaste «la elegí a propósito» nunca aparecen.</p>
            <p v-if="data.cuts.tied" class="note warn">{{ data.cuts.tied }} cartas empatan{{ data.cuts.no_edhrec_data ? ' sin datos en EDHREC para este comandante' : '' }}: los datos no permiten elegir entre ellas, así que eliges tú {{ data.cuts.tie_slots }}{{ data.cuts.recommended ? ` (además de las ${data.cuts.recommended} con menos encaje)` : '' }}.</p>
            <div class="cards-grid">
              <CardTile v-for="c in data.cuts.candidates" :key="c.name" :name="c.name" :oracle-id="c.oracleId" :type="c.type" :dim="!c.recommended && !c.tied" :list="data.cuts.candidates">
                <span v-if="c.recommended" class="chip warn">Menor encaje</span>
                <span v-else-if="c.tied" class="chip">Empatada · decisión manual</span>
                <PctBar :value="c.inclusion" label="Inclusión en EDHREC" />
                <SynergyChip :value="c.synergy" />
                <span v-if="c.why?.length" class="small">{{ c.why.join(' · ') }}</span>
                <span v-for="x in c.surplus" :key="x.role" class="small" style="color: var(--gd)">{{ ROLE_LABEL[x.role] }}: {{ x.have }} en el mazo, lo normal {{ x.avg }}</span>
                <span v-for="x in c.needed" :key="x.role" class="small" style="color: var(--wn)">{{ ROLE_LABEL[x.role] }}: {{ x.have }} en el mazo, lo normal {{ x.avg }}</span>
              </CardTile>
            </div>
          </div>
        </details>
        <p v-else class="aviso code" :style="{ color: size.ok ? colors.accent : 'var(--wn)' }">{{ size.text }}{{ size.ok ? ' ✓' : '' }}</p>
        <p v-for="t in chosenThemes.filter((x: any) => !x.ready)" :key="t.theme" class="aviso code muted">Estrategia {{ t.name }}: sus datos llegan con la próxima actualización diaria</p>
        <p v-if="!data.edhrec" class="aviso code muted">EDHREC aún sin datos para este comandante</p>
        <div v-if="data.manaPlan" id="avisos-mana" class="mplan">
          <div class="mleg code muted"><span style="color: var(--gd)">● Enderezada</span><span style="color: var(--gd)">◐ Condición fácil</span><span style="color: #C98A00">◐ Condición difícil</span><span style="color: var(--wn)">○ Siempre girada</span><span>Toca una carta para ver su ficha</span></div>
          <div v-for="g in data.manaPlan.groups" :key="g.kind" class="mgroup">
            <div class="between mghead"><span class="code" :style="{ color: g.kind === 'gasto' ? colors.accent : 'var(--wn)' }">{{ g.title }} <InfoTip :label="g.title">{{ g.info }}</InfoTip></span><span class="code muted hide-sm">Entra ⇄ Sale</span></div>
            <p v-if="g.empty" class="small muted">{{ g.empty }}</p>
            <div v-for="k in g.sinks ?? []" :key="k.name" class="mrow sinkrow">
              <CardLink :name="k.name" :card="k" :list="g.sinks"><span class="mcard"><img v-if="k.oracleId" :src="`/img/small/${k.oracleId}`" alt="" loading="lazy" width="34" height="47"><span v-else class="ph" /><b>{{ k.name }}</b></span></CardLink>
              <span class="small muted">{{ (k.type ?? '').split('—')[0] }} · {{ Math.round(k.inclusion) }} % con este comandante</span>
              <span class="code msrc" :style="{ color: k.free ? 'var(--gd)' : 'var(--mu)' }">{{ k.free ? 'Libre' : 'No está en la colección' }}</span>
            </div>
            <div v-for="(s, i) in g.swaps" :key="g.kind + i" class="mrow" :class="{ dim: s.in.tier === 4 }">
              <button type="button" class="mcard" :aria-label="`Ver ${s.in.name}`" @click="openMana(s.in)"><img v-if="cardImg(s.in)" :src="cardImg(s.in)!" alt="" loading="lazy" width="34" height="47"><span v-else class="ph" /><b>{{ s.in.name }}</b></button>
              <span class="muted marrow" aria-hidden="true">⇄</span>
              <button type="button" class="mcard" :aria-label="`Ver ${s.out.name}`" @click="openMana(s.out)"><img v-if="cardImg(s.out)" :src="cardImg(s.out)!" alt="" loading="lazy" width="34" height="47"><span v-else class="ph" /><span><b>{{ s.out.name }}</b><span v-if="s.out.note" class="small muted mnote">{{ s.out.note }}</span></span></button>
              <span class="code mtier" :style="{ color: tierColor(s.in.tier) }" :title="s.in.why">{{ tierDot(s.in.tier) }} {{ s.in.tierLabel }}</span>
              <span class="mgain"><span v-for="c in s.gains" :key="c" class="code">{{ c === 'T' ? 'Tierra' : '' }}<i v-if="c !== 'T'" :style="{ background: PIP[c] }" />+1</span></span>
              <span class="code msrc" :style="{ color: s.in.src === 'compra' ? 'var(--mu)' : 'var(--gd)' }">{{ s.in.src === 'compra' ? fmtClp(s.in.clp) : s.in.src === 'basica' ? 'Básica' : 'Libre' }}</span>
              <button v-if="canEdit" type="button" class="btn small mapply" :disabled="!!busySwap" @click="applySwap(s)">{{ s.in.src === 'compra' ? 'Comprar' : 'Aplicar' }}</button>
            </div>
          </div>
        </div>
      </section>
      <CardByName v-model:index="manaModalIdx" :list="manaModalList" />

    </template>

    <!-- Celular: opciones de una función en un panel desde abajo -->
    <div v-if="isMobile && openRole" class="sheet-bg" @click="openRole = null">
      <div class="sheet" role="dialog" aria-modal="true" :aria-label="`Opciones de ${ROLE_LABEL[openRole]}`" @click.stop>
        <div class="between sheet-head"><b class="code">{{ ROLE_LABEL[openRole] }} · opciones</b><button type="button" class="btn link code" @click="openRole = null">Cerrar ✕</button></div>
 <div v-if="canEdit" class="rchoice small"><b class="code">Elección del mazo</b>
          <span class="seg"><button type="button" :class="{ on: !roleChoice(openRole) }" @click="saveChoice(openRole, null)">Rango normal</button><button type="button" :class="{ on: roleChoice(openRole)?.mode === 'none' }" @click="saveChoice(openRole, { mode: 'none' })">No lo juego</button><button type="button" :class="{ on: roleChoice(openRole)?.mode === 'min' }" @click="saveChoice(openRole, { mode: 'min', n: roleChoice(openRole)?.n ?? 0 })">Mínimo propio</button></span>
          <label v-if="roleChoice(openRole)?.mode === 'min'">mínimo <input type="number" min="0" max="30" :value="roleChoice(openRole).n" style="width: 60px" @change="saveChoice(openRole!, { mode: 'min', n: Number(($event.target as HTMLInputElement).value) })"></label></div>
        <RoleOptions :deck-id="id" :role="openRole" :label="ROLE_LABEL[openRole] ?? openRole" :commander="data.deck.commanders[0] ?? data.deck.name" :can-edit="canEdit" />
      </div>
    </div>

    <!-- Partidas -->
    <section v-else-if="tab === 'partidas'" class="stack">
      <section class="card">
        <h2>Cómo rinde en la mesa</h2>
        <div class="gstats">
          <div><p class="code muted">Partidas</p><p class="h big">{{ data.games.played }}</p></div>
          <div><p class="code muted">Ganadas</p><p class="h big" :style="{ color: colors.accent }">{{ data.games.won }}</p></div>
          <div><p class="code muted">% victorias</p><p class="h big">{{ data.games.winRate == null ? '—' : data.games.winRate + '%' }}</p><p v-if="data.games.expected" class="code muted">Esperable ~{{ data.games.expected }}% con estas mesas</p></div>
          <div><p class="code muted">Gana en</p><p class="h big">{{ data.games.avgWinTurn ? 'T' + fmtNum(data.games.avgWinTurn) : '—' }}</p><p class="code muted">Turno promedio</p></div>
        </div>
      </section>
      <section class="card">
        <h2>Anotar partida</h2>
        <div class="gform">
          <label class="field">Fecha<input v-model="gameForm.playedOn" type="date"></label>
          <div class="field">Jugadores<span class="seg"><button v-for="n in [2, 3, 4, 5, 6]" :key="n" type="button" :class="{ on: gameForm.players === n }" @click="gameForm.players = n">{{ n }}</button></span></div>
          <div class="field">Lugar<span class="seg"><button v-for="n in gameForm.players" :key="n" type="button" :class="{ on: gameForm.place === n }" @click="gameForm.place = gameForm.place === n ? null : n">{{ n === 1 ? '1º ganó' : n + 'º' }}</button></span></div>
          <label class="field">Turno en que terminó<input v-model.number="gameForm.turn" type="number" min="1" max="40" placeholder="Opcional"></label>
          <label class="field">Cómo ganó<input v-model="gameForm.how" maxlength="120" placeholder="Combate, veneno, comandante… (opcional)"></label>
          <label class="field">Cartas destacadas<input v-model="gameForm.cards" list="deck-card-names-g" placeholder="Separadas por coma (opcional)"></label>
          <datalist id="deck-card-names-g"><option v-for="c in data.cards" :key="c.name" :value="c.name" /></datalist>
        </div>
        <div class="field">¿Qué faltó o sobró en esta partida? <span class="small muted">(ayuda a afinar el análisis)</span>
          <span class="lchips">
            <button type="button" class="chip" :class="{ on: gameForm.feedback && !gameForm.lacked.length }" @click="gameForm.lacked = []; gameForm.feedback = !gameForm.feedback || !!gameForm.lacked.length">Nada, anduvo bien</button>
            <button v-for="[k, l] in LACK" :key="k" type="button" class="chip" :class="{ on: gameForm.lacked.includes(k) }" @click="toggleLack(k)">{{ l }}</button>
          </span>
        </div>
        <label class="field">Nota (también queda en la bitácora)<textarea v-model="gameForm.note" rows="2" maxlength="1000" style="font-family: var(--font); font-size: 16px; min-height: 70px" /></label>
        <button type="button" class="btn primary" style="align-self: flex-start" @click="saveGame">Guardar partida</button>
      </section>
      <section v-if="data.games.withFeedback" class="card">
        <h2>Qué ha faltado</h2>
        <p class="small muted">En {{ data.games.withFeedback }} partida{{ data.games.withFeedback > 1 ? 's' : '' }} con respuesta. Se muestra junto a Funciones y Base de maná; no cambia ningún cálculo.</p>
        <div class="lsum">
          <span v-for="[k, l] in LACK" :key="k" class="small"><b class="num" :style="{ color: data.games.lacked[k] ? 'var(--wn)' : 'var(--mu)' }">{{ data.games.lacked[k] ?? 0 }}</b> {{ l.toLowerCase() }}</span>
        </div>
      </section>
      <section class="card">
        <h2>Historial de partidas</h2>
        <p v-if="!data.games.list.length" class="small muted">Sin partidas anotadas todavía.</p>
        <div v-else class="scroll"><table>
          <thead><tr><th>Fecha</th><th class="r">Jug.</th><th class="r">Lugar</th><th class="r">Turno</th><th class="hide-sm">Cómo</th><th>Faltó</th><th>Nota</th><th /></tr></thead>
          <tbody>
            <tr v-for="g in data.games.list" :key="g.id">
              <td class="num muted">{{ fmtDate(g.played_on) }}</td><td class="num r">{{ g.players }}</td>
              <td class="num r" :style="{ color: g.place === 1 ? colors.accent : undefined }">{{ g.place ? g.place + 'º' : '—' }}</td>
              <td class="num r">{{ g.turn ?? '—' }}</td><td class="small hide-sm">{{ g.how ?? '—' }}</td>
              <td class="small"><span v-if="g.lacked.length" style="color: var(--wn)">{{ g.lacked.map((k: string) => LACK_LABEL[k] ?? k).join(', ') }}</span><span v-else-if="g.feedback" class="muted">nada</span><span v-else class="muted">—</span></td>
              <td class="small muted">{{ g.note ?? '' }}<template v-if="g.cards.length"> · {{ g.cards.join(', ') }}</template></td>
              <td><button v-if="canEdit" type="button" class="btn link code" @click="delGame(g.id)">Borrar</button></td>
            </tr>
          </tbody>
        </table></div>
      </section>
    </section>

    <!-- Estrategia -->
    <section v-else-if="tab === 'estrategia'" class="stack">
      <PlanEditor :deck-id="Number(id)" :plan="(data as any).plan" :can-edit="canEdit" @saved="refresh()" />
      <section class="card">
        <div class="between"><h2>Cómo funciona el mazo</h2><span class="code muted">{{ data.profile.saved ? 'Confirmado' : 'Detectado del comandante' }}</span></div>
        <p class="small muted">Lo leí del texto del comandante. Confírmalo o corrígelo: cambia la base de maná, las funciones y las sugerencias.</p>
        <div class="peng">
          <label class="prow"><input v-model="prof.mana.on" type="checkbox" :disabled="!canEdit"><span><b>Motor de maná</b><span class="small muted">{{ data.profile.mana.label || 'El comandante (u otra pieza central) genera maná extra' }}</span></span></label>
          <div v-if="prof.mana.on" class="pnums small"><label>Cuenta como <input v-model.number="prof.mana.ramp_equiv" type="number" min="0" max="20" :disabled="!canEdit"> cartas de ramp</label><label>Resta <input v-model.number="prof.mana.lands_less" type="number" min="0" max="10" :disabled="!canEdit"> tierras recomendadas</label></div>
          <label class="prow"><input v-model="prof.draw.on" type="checkbox" :disabled="!canEdit"><span><b>Motor de robo</b><span class="small muted">{{ data.profile.draw.label || 'El comandante roba cartas por sí solo' }}</span></span></label>
          <div v-if="prof.draw.on" class="pnums small"><label>Baja el mínimo de Robo en <input v-model.number="prof.draw.robo_less" type="number" min="0" max="8" :disabled="!canEdit"></label></div>
          <label class="prow"><input v-model="prof.few_lands" type="checkbox" :disabled="!canEdit"><span><b>Pocas tierras a propósito</b><span class="small muted">Nunca avisar que faltan tierras en este mazo</span></span></label>
          <div class="prow"><span><b>Base de maná</b><span class="small muted">Meta de «a tiempo» y mulligans que se hacen buscando una buena mano</span></span></div>
          <div class="pnums small">
            <label>Meta <select v-model.number="prof.mana_target" :disabled="!canEdit"><option v-for="t in [0.65, 0.7, 0.75, 0.8, 0.9]" :key="t" :value="t">{{ Math.round(t * 100) }} %</option></select></label>
            <label>Mulligans <select v-model.number="prof.mulligans" :disabled="!canEdit"><option v-for="n in [0, 1, 2, 3]" :key="n" :value="n">{{ n === 0 ? 'ninguno' : `hasta ${n}` }}</option></select></label>
          </div>
        </div>
        <div v-if="canEdit" class="row" style="gap: 10px; margin-top: 12px"><button type="button" class="btn primary small" :disabled="savingProf" @click="saveProfile">{{ savingProf ? 'Guardando…' : 'Guardar' }}</button><span v-if="profMsg" class="small muted">{{ profMsg }}</span></div>
      </section>
      <MechanicsPanel :deck-id="Number(id)" :can-edit="canEdit" />
      <section class="card">
        <h2>Estrategia del mazo</h2>
        <p class="small muted">Las estrategias son los temas de EDHREC para este comandante. Al elegir una, sus números aparecen como columna aparte (al lado de los generales) en las opciones por función y en las sugerencias. No cambian ningún puntaje: solo te dan el dato.</p>
        <label class="field">Descripción en palabras propias (opcional)
          <textarea v-model="draftNote" rows="2" maxlength="500" placeholder="Ej.: gano vidas para generar maná y bajar criaturas enormes" style="font-family: var(--font); font-size: 16px; min-height: 70px" />
        </label>
      </section>
      <section class="card">
        <div class="between"><h2>Parecido del mazo con cada estrategia</h2><span class="code muted">EDHREC · {{ data.themes.list.length }} estrategias</span></div>
        <p class="small muted">Parecido = cuántas de las cartas características de esa estrategia (las que se juegan bastante más ahí que en el comandante en general) ya están en el mazo. Se calcula para las estrategias más jugadas y las que elijas.</p>
        <p v-if="!data.themes.list.length" class="note warn">Las estrategias se descargan en la próxima actualización diaria.</p>
        <div v-else class="scroll"><table>
          <thead><tr><th class="w-i" /><th>Estrategia</th><th class="r hide-sm">Mazos</th><th>Parecido con el mazo</th><th class="hide-sm">Cartas características del mazo</th></tr></thead>
          <tbody>
            <tr v-for="t in themeRows" :key="t.theme" class="trow" @click="toggleTheme(t.theme)">
              <td><input type="checkbox" :checked="draftThemes.includes(t.theme)" :aria-label="`Elegir ${t.name}`" @click.stop="toggleTheme(t.theme)"></td>
              <td><b>{{ t.name }}</b></td>
              <td class="num r hide-sm">{{ t.numDecks.toLocaleString('es-CL') }}</td>
              <td><span v-if="t.match != null" class="row" style="gap: 8px; flex-wrap: nowrap"><PctBar :value="t.match" label="Parecido" /><span class="small muted">{{ t.have }} de {{ t.key }}</span></span><span v-else class="small muted">{{ t.chosen ? 'llega con la próxima actualización' : '—' }}</span></td>
              <td class="small muted hide-sm">{{ t.cards.slice(0, 4).join(', ') }}{{ t.cards.length > 4 ? '…' : '' }}</td>
            </tr>
          </tbody>
        </table></div>
        <button v-if="hiddenThemes > 0" type="button" class="btn link code" style="align-self: flex-start" @click="showAllThemes = true">Ver las {{ hiddenThemes }} restantes ▸</button>
        <div class="row"><button type="button" class="btn primary" @click="saveStrategy">Guardar estrategia</button><span class="small muted">{{ draftThemes.length ? `Elegidas: ${draftThemes.length}` : 'Ninguna elegida' }}</span></div>
      </section>
    </section>

    <!-- EDHREC -->
    <template v-else-if="tab === 'edhrec'">
      <p v-if="!data.edhrec" class="note warn">EDHREC se descarga en el próximo job diario.</p>
      <template v-else>
        <section class="card">
          <h2>Muy jugadas con este comandante y que no están en el mazo</h2>
          <p class="small muted">Barra = % de {{ data.edhrec.numDecks.toLocaleString('es-CL') }} mazos que la juegan<span v-if="data.edhrec.smallSample"> · muestra pequeña: tómalo con cuidado</span>. Toca la carta para ver su ficha.</p>
          <div class="cards-grid">
            <CardTile v-for="c in data.edhrec.popularMissing" :key="c.name" :name="c.name" :oracle-id="c.oracleId" :type="c.type" :list="data.edhrec.popularMissing">
              <PctBar :value="c.inclusion" label="Inclusión en EDHREC" />
              <div class="row"><SynergyChip :value="c.synergy" /><span class="small num">{{ fmtClp(c.clp) }}</span></div>
              <span v-if="wish.has(c.name)" class="code small good">✓ En compras</span>
              <button v-else type="button" class="obtn" style="align-self: flex-start" @click="canEdit ? addWish(c.name) : askEdit()">+ Compras</button>
            </CardTile>
          </div>
        </section>
        <section class="card">
          <h2>Elecciones propias</h2>
          <p class="small muted">Cartas que EDHREC registra poco (menos de {{ data.picks.low }} %) o nada con este comandante. Que no tenga dato no la hace mala: aquí ves si se justifica por la estrategia, por el comandante o por la función que cubre.</p>
          <template v-if="data.picks.ready">
            <div class="seg" role="radiogroup" aria-label="Filtrar">
              <button v-for="f in PICK_FILTERS" :key="f.key" type="button" role="radio" :aria-checked="pickFilter === f.key" :class="{ on: pickFilter === f.key }" @click="pickFilter = f.key">{{ f.label }} {{ pickCount(f.key) }}</button>
            </div>
            <div class="cards-grid">
              <CardTile v-for="c in shownPicks" :key="c.name" :name="c.name" :oracle-id="c.oracleId" :type="c.type" :list="shownPicks">
                <span class="chip" :class="c.verdict === 'sin_razon' ? 'warn' : 'ok'">{{ VERDICT[c.verdict] }}</span>
                <span class="small"><b>EDHREC:</b> {{ c.inclusion == null ? 'sin registro con este comandante' : `${fmtPct(c.inclusion)} de los mazos` }}</span>
                <span v-for="t in c.themes" :key="t.name" class="small good">Estrategia {{ t.name }}: {{ fmtPct(t.inclusion) }}</span>
                <span v-if="!c.themes.length && c.strategy_tags.length" class="small good">Sirve a la estrategia: {{ c.strategy_tags.map((x: any) => x.label).join(', ') }}</span>
                <span v-if="c.commander_tags.length" class="small good">Activa a {{ data.deck.commanders[0].split(',')[0] }}: {{ c.commander_tags.map((x: any) => x.label).join(', ') }}</span>
                <span v-for="r in c.roles" :key="r.role" class="small" :class="{ good: r.status === 'falta', bad: r.status === 'sobra' }">{{ ROLE_LABEL[r.role] }}: {{ r.status === 'falta' ? 'falta' : r.status === 'sobra' ? 'sobra' : 'en rango' }} ({{ r.have }}, rango {{ r.lo }}–{{ r.hi }})</span>
                <span v-if="c.keepReason" class="small muted">«{{ c.keepReason }}»</span>
                <template v-if="canEdit">
                  <div v-if="keepOpen === c.name" class="keepbox">
                    <input v-model="keepReason" placeholder="¿Por qué? (opcional, va a la bitácora)" aria-label="Motivo">
                    <span class="outrow"><button type="button" class="obtn" @click="setKeep(c.name, true)">Guardar</button><button type="button" class="obtn" @click="keepOpen = null">Cancelar</button></span>
                  </div>
                  <button v-else-if="!c.kept" type="button" class="obtn" @click="keepOpen = c.name; keepReason = ''">La elegí a propósito</button>
                  <button v-else type="button" class="obtn" @click="setKeep(c.name, false)">Quitar marca</button>
                </template>
              </CardTile>
            </div>
            <p v-if="!shownPicks.length" class="small muted">Nada en este grupo.</p>
          </template>
          <p v-else class="note">Este análisis se completa con el próximo «Actualizar análisis».</p>
          <p class="small muted">Datos de EDHREC del {{ fmtDate(data.edhrec.fetchedAt) }} · <a :href="`https://edhrec.com/commanders/${data.edhrec.slug}`" target="_blank" rel="noopener">ver en EDHREC</a></p>
        </section>
      </template>
    </template>

    <!-- Cartas -->
    <section v-else-if="tab === 'cartas'" class="stack">
      <section class="card">
        <div class="between" style="align-items: baseline; flex-wrap: wrap; gap: 8px">
          <h2>Presupuesto</h2>
          <span class="tag" :style="{ color: budget.over.length ? 'var(--wn)' : colors.accent }">{{ budget.over.length ? `No es budget · ${budget.over.length} carta${budget.over.length > 1 ? 's' : ''} sobre US$10` : '✓ Budget: todas bajo US$10' }}</span>
        </div>
        <p class="small muted">Precio de la impresión no foil más barata en Card Kingdom (NM, con stock si hay). {{ budget.missing ? `${budget.missing} sin precio.` : '' }}</p>
        <div v-if="budget.over.length" class="scroll"><table>
          <thead><tr><th class="w-img" /><th>Carta</th><th class="r">US$</th><th class="r">CLP</th></tr></thead>
          <tbody>
            <tr v-for="c in budget.over" :key="c.name">
              <td><button v-if="c.oracleId" type="button" class="hthumb" :aria-label="`Ver ${c.name} en grande`" @click="openCard(c, budget.over)"><img :src="`/img/small/${c.oracleId}`" alt="" width="30" height="42" loading="lazy"></button></td>
              <td><button type="button" class="nameb" @click="openCard(c, budget.over)">{{ c.name }}</button> <span v-if="c.section === 'commander'" class="chip ac">Comandante</span></td>
              <td class="num r">{{ c.usd.toFixed(2) }}</td>
              <td class="num r">{{ fmtClp(c.clp) }}</td>
            </tr>
          </tbody>
          <tfoot><tr><td /><td class="small muted">Total de estas cartas</td><td class="num r"><b>{{ budget.overUsd.toFixed(2) }}</b></td><td /></tr></tfoot>
        </table></div>
      </section>
      <div v-if="data.precon || canEdit" class="card stack precon">
        <div class="between" style="align-items: baseline">
          <h2>Precon</h2>
          <button v-if="canEdit && data.precon" type="button" class="btn link small" @click="setPrecon(null)">Quitar</button>
        </div>
        <template v-if="data.precon">
          <p class="small"><b>{{ data.precon.name }}</b><span v-if="data.precon.code" class="code muted"> · {{ data.precon.code }}</span></p>
          <p v-if="!data.precon.ready" class="small muted">La lista oficial se baja con «Actualizar análisis» o el job diario.</p>
          <template v-else>
            <div class="pstats">
              <div><b class="num">{{ data.precon.same }}</b><span class="small muted">iguales al precon</span></div>
              <div><b class="num" :style="{ color: data.precon.missing.length ? 'var(--wn)' : 'var(--gd)' }">{{ data.precon.missing.length }}</b><span class="small muted">faltan del precon</span></div>
              <div><b class="num">{{ data.precon.added.length }}</b><span class="small muted">agregadas</span></div>
            </div>
            <p class="small muted">Las cartas del precon no se proponen para sacar en las sugerencias.</p>
            <div v-if="data.precon.missing.length" class="stack" style="gap: 6px">
              <p class="code muted">Faltan del precon</p>
              <div v-for="m in data.precon.missing" :key="m.name" class="prow2">
                <CardTile :name="m.name" :oracle-id="m.oracleId" :list="data.precon.missing">
                  <div v-if="canEdit && data.precon.added.length" class="row" style="gap: 6px; flex-wrap: wrap">
                    <select v-model="pBack[m.name]" :aria-label="`Qué sale para que vuelva ${m.name}`" class="psel">
                      <option value="" disabled>Sale…</option>
                      <option v-for="a in data.precon.added" :key="a" :value="a">{{ a }}</option>
                    </select>
                    <button type="button" class="btn small" @click="putBack(m.name)">Volver a poner</button>
                  </div>
                </CardTile>
              </div>
            </div>
            <details v-if="data.precon.added.length"><summary class="code muted">Agregadas ({{ data.precon.added.length }})</summary>
              <p class="small"><CardLink v-for="(a, i) in data.precon.added" :key="a" :name="a">{{ a }}{{ i < data.precon.added.length - 1 ? ' · ' : '' }}</CardLink></p>
            </details>
          </template>
        </template>
        <div v-else-if="canEdit && data.preconGuess?.length" class="row" style="gap: 8px; flex-wrap: wrap; align-items: center">
          <span class="small">Precon con este comandante:</span>
          <button v-for="g in data.preconGuess" :key="g.file" type="button" class="btn small" @click="setPrecon(g.file)">Es «{{ g.name }}»</button>
        </div>
        <form v-if="canEdit && !data.precon" class="row" style="gap: 8px; flex-wrap: wrap" @submit.prevent="pickPrecon">
          <input v-model="pq" list="precon-opts" placeholder="Buscar precon (nombre, código o comandante)" aria-label="Precon" style="flex: 1; min-width: 220px">
          <datalist id="precon-opts"><option v-for="o in pOpts" :key="o.file" :value="`${o.name} (${o.code ?? ''})`">{{ o.date }}</option></datalist>
          <button class="btn" type="submit">Es este precon</button>
        </form>
      </div>
      <div class="seg" role="radiogroup" aria-label="Vista">
        <button type="button" role="radio" :aria-checked="view === 'galeria'" :class="{ on: view === 'galeria' }" @click="view = 'galeria'">Galería</button>
        <button type="button" role="radio" :aria-checked="view === 'lista'" :class="{ on: view === 'lista' }" @click="view = 'lista'">Lista</button>
      </div>
      <form v-if="canEdit" class="addcard" @submit.prevent="addCard">
        <input v-model="newCard" list="ac-cards" placeholder="Agregar carta (nombre en inglés)" aria-label="Carta a agregar" required>
        <datalist id="ac-cards"><option v-for="n in suggestNames" :key="n" :value="n" /></datalist>
        <input v-model="newReason" placeholder="Motivo (opcional)" aria-label="Motivo">
        <button class="btn primary" type="submit">Agregar</button>
        <div v-if="ownHits.length" class="ownhits" role="listbox" aria-label="En tu colección">
          <span class="code muted small">Coincidencias</span>
          <button v-for="r in ownHits" :key="r.name" type="button" role="option" class="ownhit" @click="newCard = r.name; ownHits = []">
            <span><b>{{ r.name }}</b><span v-if="r.printed" class="small muted"> · {{ r.printed }}</span></span><span class="small muted">{{ ownWhere(r) }}</span>
          </button>
        </div>
      </form>
      <template v-if="view === 'galeria'">
        <div v-for="g in groups.filter(x => x.key !== 'Basic')" :key="g.key" class="stack">
          <h2>{{ g.label }} <span class="muted small">· {{ g.count }}</span></h2>
          <div class="gallery">
            <figure v-for="c in g.cards" :key="c.section + c.name" class="gcard">
              <button type="button" class="gopen" :aria-label="`Ver ${c.name} en grande`" @click="openCard(c, galleryFlat)">
                <img v-if="c.oracleId" :src="`/img/normal/${c.oracleId}`" :alt="c.name" loading="lazy" decoding="async" width="146" height="204">
                <div v-else class="gph">{{ c.name }}</div>
              </button>
              <figcaption class="small">{{ c.quantity > 1 ? `${c.quantity} × ` : '' }}{{ c.name }}<span v-if="c.gameChanger" class="chip warn">GC</span></figcaption>
              <div v-if="canEdit && c.section !== 'commander'" class="outrow">
                <template v-if="confirmOut === c.name"><span class="small">¿Sacar?</span><button type="button" class="obtn danger" @click="removeCard(c.name)">Sí</button><button type="button" class="obtn" @click="confirmOut = null">No</button></template>
                <button v-else type="button" class="obtn" :aria-label="`Sacar ${c.name}`" @click="confirmOut = c.name">− Sacar</button>
              </div>
            </figure>
          </div>
        </div>
      </template>
      <CardModal :card="modalCard" :role-label="ROLE_LABEL" :has-prev="modalIdx > 0" :has-next="modalIdx >= 0 && modalIdx < modalList.length - 1" @close="closeCard" @prev="modalIdx--" @next="modalIdx++" />
      <div v-if="basicRows.length" class="stack">
        <h2>Tierras básicas <span class="muted small">· {{ basicRows.reduce((a, b) => a + b.quantity, 0) }}</span></h2>
        <div class="gallery">
          <figure v-for="b in basicRows" :key="b.name" class="gcard" :class="{ zero: !b.quantity }">
            <button type="button" class="gopen" :aria-label="`Ver ${b.name} en grande`" @click="openCard({ ...b, type: 'Basic Land — ' + b.name, img: basicImg(b.name)?.replace('/img/p/normal/', '/img/p/large/') }, [])">
              <img v-if="basicImg(b.name)" :src="basicImg(b.name)" :alt="b.name" loading="lazy" decoding="async" width="146" height="204">
              <div v-else class="gph">{{ b.name }}</div>
            </button>
            <figcaption class="small">{{ b.quantity }} × {{ b.name }}</figcaption>
            <div v-if="canEdit" class="stepper" role="group" :aria-label="`Cantidad de ${b.name}`">
              <button type="button" class="obtn" :disabled="!b.quantity || basicBusy" :aria-label="`Quitar un ${b.name}`" @click="stepBasic(b.name, -1)">−</button>
              <span class="num">{{ b.quantity }}</span>
              <button type="button" class="obtn" :disabled="basicBusy" :aria-label="`Agregar un ${b.name}`" @click="stepBasic(b.name, 1)">+</button>
            </div>
          </figure>
        </div>
        <p v-if="(data as any).basics && Object.keys((data as any).basics).length" class="small muted">Arte completo de {{ Object.values<any>((data as any).basics)[0]?.setName ?? 'la edición del comandante' }}.</p>
      </div>
      <div v-if="view !== 'galeria'" class="card"><div class="scroll"><table>
        <thead><tr><th>Carta</th><th>Tipo</th><th>Funciones</th><th class="r">Inclusión</th><th class="r">Precio</th><th v-if="canEdit"><span class="sr">Sacar</span></th></tr></thead>
        <tbody>
          <tr v-for="c in data.cards" :key="c.section + c.name">
            <td><button type="button" class="nameb" :aria-label="`Ver ${c.name} en grande`" @click="openCard(c, data.cards)">{{ c.quantity > 1 ? `${c.quantity} × ` : '' }}{{ c.name }}</button> <span v-if="c.section === 'commander'" class="chip ac">Comandante</span> <span v-if="c.gameChanger" class="chip warn">Game Changer</span><span v-if="c.missingData" class="chip warn">Sin datos</span></td>
            <td class="small muted">{{ c.type }}</td>
            <td>
              <template v-if="editing === c.name">
                <span class="row small"><label v-for="[k, l] in ROLE_OPTIONS" :key="k"><input v-model="draftRoles" type="checkbox" :value="k"> {{ l }}</label></span>
                <span class="row"><button class="btn link" type="button" @click="saveRoles(c.name, draftRoles)">Guardar</button><button class="btn link" type="button" @click="saveRoles(c.name, null)">Volver a Scryfall</button><button class="btn link" type="button" @click="editing = null">Cancelar</button></span>
              </template>
              <template v-else>
                <span class="roles">
                  <span v-for="r in c.roles" :key="r" class="rchip">{{ ROLE_LABEL[r] }}</span>
                  <span v-if="!c.roles.length" class="muted small">Sin función</span>
                  <span v-if="c.rolesOverride" class="muted small">(corregido)</span>
                  <button v-if="me?.owner" class="obtn" type="button" :aria-label="`Editar funciones de ${c.name}`" title="Editar funciones" @click="editRoles(c)">✎</button>
                </span>
              </template>
            </td>
            <td class="r num">{{ fmtPct(c.inclusion) }}</td>
            <td class="r num">{{ fmtClp(c.clp) }}</td>
            <td v-if="canEdit" class="r">
              <template v-if="c.section !== 'commander'">
                <span v-if="confirmOut === c.name" class="outrow"><button type="button" class="obtn danger" @click="removeCard(c.name)">Sacar</button><button type="button" class="obtn" @click="confirmOut = null">No</button></span>
                <button v-else type="button" class="obtn" :aria-label="`Sacar ${c.name}`" title="Sacar del mazo" @click="confirmOut = c.name">−</button>
              </template>
            </td>
          </tr>
        </tbody>
      </table></div></div>
    </section>

    <!-- Bitácora -->
    <section v-else-if="tab === 'bitacora'" class="stack" style="max-width: 760px">
      <div v-if="canEdit" class="card">
        <label class="field">Nueva nota<textarea v-model="note" rows="4" placeholder="¿Qué pasó en la partida? ¿Por qué cambiaste algo?" style="font-family: var(--font); font-size: 16px; min-height: 100px" /></label>
        <div class="between"><span class="small muted">Las cartas del mazo que nombres quedan ligadas a la nota.</span><button class="btn primary" type="button" :disabled="!note.trim()" @click="addNote">Guardar</button></div>
      </div>
      <p v-else class="small muted"><a href="/editar">Entra para editar</a> y escribir notas.</p>
      <article v-for="j in data.journal" :key="j.id" class="card">
        <div class="between small muted"><span>Nota</span><span>{{ fmtDate(j.created_at) }}</span></div>
        <p style="white-space: pre-wrap">{{ j.body }}</p>
        <div v-if="j.cards.length" class="row"><span v-for="c in j.cards" :key="c" class="chip ac">{{ c }}</span></div>
        <button v-if="canEdit" class="btn link small" type="button" style="align-self: flex-start" @click="delNote(j.id)">Borrar</button>
      </article>
      <p v-if="!data.journal.length" class="muted small">Sin notas todavía.</p>
    </section>

    <!-- Historial -->
    <section v-else class="stack" style="max-width: 760px">
      <article v-for="v in data.history" :key="v.id" class="card" style="background: var(--chg)">
        <div class="between small muted"><span>Versión {{ v.id }}{{ v.note ? ` · ${v.note}` : '' }}</span><span>{{ fmtDate(v.created_at) }}</span></div>
        <p v-if="!v.changes.length" class="small muted">Lista inicial.</p>
        <div v-for="ch in v.changes" :key="ch.id" class="between hrow">
          <span class="row" style="gap: 10px; align-items: center">
            <button type="button" class="hthumb" :aria-label="`Ver ${ch.card_name} en grande`" @click="cardView.open({ name: ch.card_name, oracleId: ch.oracle_id }, v.changes.map((x: any) => ({ name: x.card_name, oracleId: x.oracle_id })))">
              <img v-if="ch.oracle_id" :src="`/img/small/${ch.oracle_id}`" alt="" width="36" height="50" loading="lazy">
              <span v-else class="hnoimg" />
            </button>
            <b :style="{ color: ch.direction === 'in' ? 'var(--gd)' : 'var(--rd)' }">{{ ch.direction === 'in' ? '+' : '−' }}{{ ch.quantity }}</b>
            <button type="button" class="nameb" @click="cardView.open({ name: ch.card_name, oracleId: ch.oracle_id }, v.changes.map((x: any) => ({ name: x.card_name, oracleId: x.oracle_id })))">{{ ch.card_name }}</button>
          </span>
          <span class="small muted">{{ ch.reason || 'sin motivo' }}</span>
        </div>
      </article>
    </section>
  </main>
  </div>
  <main v-else class="wrap"><p class="note err">{{ loadError?.statusMessage || 'No se pudo cargar el mazo.' }}</p></main>
</template>

<style scoped>
.tri { display: grid; grid-template-columns: minmax(300px, 400px) minmax(0, 1fr); gap: 44px; align-items: start; max-width: 1400px; margin: 0 auto; padding: 0 clamp(16px, 3.4vw, 44px); }
.side { position: sticky; top: 62px; max-height: calc(100vh - 62px); overflow: auto; padding: 22px 0 28px; display: flex; flex-direction: column; gap: 12px; scrollbar-width: none; }
.back { color: var(--ink); }
.sart { aspect-ratio: 626 / 457; background-size: cover; background-position: center 25%; border-top: 6px solid var(--d-accent); }
.dname { font-size: clamp(26px, 2.7vw, 42px); overflow-wrap: anywhere; }
.spec td { padding: 7px 10px 7px 0; }
.spec .big { font-size: 15px; }
.tri-main { max-width: none; margin: 0; padding: 22px 0 96px; }
.wide { grid-column: 1 / -1; }
.strat { display: flex; flex-direction: column; gap: 2px; text-decoration: none; color: var(--ink); border-left: 3px solid var(--d-accent); padding: 2px 0 2px 10px; }
.strat:hover .code { text-decoration: underline; }
.snote { color: var(--ink); }
.avisos { gap: 6px; }
.aviso { margin: 0; padding: 6px 0; border-bottom: 1px solid var(--ln); }
.aviso summary { cursor: pointer; display: flex; gap: 14px; align-items: center; flex-wrap: wrap; list-style: none; }
.aviso summary::-webkit-details-marker { display: none; }
.lnk { color: var(--ac); }
details[open] .lnk { visibility: hidden; }
.frow { cursor: pointer; }
.frow:hover td, .frow.open td { background: var(--chg); }
.frow:focus-visible { outline: 2px solid var(--ac); outline-offset: -2px; }
.chev { color: var(--mu); }
.fopen > td { padding-top: 0; border-bottom: 1px solid var(--ink); }

/* Leyendas y notas cortas */
.legend { display: flex; gap: 6px 22px; flex-wrap: wrap; align-items: center; }
.legend > span { display: inline-flex; align-items: center; gap: 8px; }
.lg-have { width: 28px; height: 10px; background: var(--d-accent); display: inline-block; }
.lg-ink { width: 28px; height: 10px; background: var(--ink); display: inline-block; }
.lg-low { width: 28px; height: 10px; background: var(--wn); display: inline-block; }
.lg-box { width: 28px; height: 14px; background: var(--ln2); outline: 1px solid var(--ink); display: inline-block; }
.lg-typ { width: 2px; height: 18px; background: var(--ink); display: inline-block; }
.fnote { display: flex; gap: 4px 22px; flex-wrap: wrap; margin: 0; }
.fnote i, .legend i.muted { font-style: italic; }
.nowrap { white-space: nowrap; }
.big2 { font-size: 16px; }
.mbg { margin: 8px 0 2px; }
.mbg > s.aft { position: absolute; inset: 0 auto 0 0; background: repeating-linear-gradient(90deg, var(--ac) 0 4px, transparent 4px 7px); }
.aftn { color: var(--ac); font-size: 14px; }
.mlink { color: var(--ac); text-transform: none; }
.mplan { margin-top: 6px; }
.mleg { display: flex; gap: 16px; flex-wrap: wrap; font-size: 11px; padding: 8px 0; }
.mgroup { margin-top: 10px; }
.mghead { border-top: 1px solid var(--ink); padding: 10px 0 4px; align-items: center; }
.mrow { display: grid; grid-template-columns: minmax(0, 1.3fr) 18px minmax(0, 1.3fr) 140px 170px 70px 90px; gap: 12px; align-items: center; padding: 8px 0; border-top: 1px solid var(--ln); }
.mrow.dim { opacity: .45; }
.peng { display: flex; flex-direction: column; margin-top: 8px; }
.prow { display: grid; grid-template-columns: 22px 1fr; gap: 10px; align-items: start; padding: 10px 0; border-top: 1px solid var(--ln); cursor: pointer; }
.prow input { width: 18px; height: 18px; margin-top: 2px; }
.prow > span { display: flex; flex-direction: column; gap: 2px; }
.pnums { display: flex; gap: 18px; flex-wrap: wrap; padding: 0 0 10px 32px; }
.pnums input { width: 56px; min-height: 32px; margin: 0 4px; }
.sinkrow { grid-template-columns: minmax(0, 1.3fr) 1fr 110px; }
.mcard { all: unset; display: inline-flex; gap: 8px; align-items: center; cursor: zoom-in; min-width: 0; }
.mcard b { text-decoration: underline dotted; text-underline-offset: 3px; }
.mcard:focus-visible { outline: 2px solid var(--ac); }
.mcard img, .mcard .ph { flex: none; width: 34px; height: 47px; border-radius: 3px; background: var(--ln); display: block; }
.mnote { display: block; }
.marrow { font-size: 18px; }
.mtier { font-size: 12px; }
.mgain { display: flex; gap: 8px; flex-wrap: wrap; }
.mgain .code { display: inline-flex; gap: 3px; align-items: center; font-size: 12px; }
.mgain i { display: inline-block; width: 10px; height: 10px; }
.msrc { font-size: 12px; }
@media (max-width: 700px) {
  .mrow { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; }
  .mcard { flex: 1 1 38%; }
  .marrow { flex: none; }
  .mtier, .mgain, .msrc { flex: none; }
  .mgain { flex-wrap: nowrap; }
  .mapply { margin-left: auto; }
}
.mbg .rbox { position: absolute; top: -4px; bottom: -4px; outline: 1px solid var(--ink); background: transparent; }
.mbfoot { align-items: center; margin-top: 8px; }
.ptabs-sm a { font-size: 12px; }
.ptable td { padding-top: 7px; padding-bottom: 7px; }
.w-img { width: 40px; }
.pthumb { width: 30px; height: 42px; object-fit: cover; border-radius: 2px; display: block; }
.dimrow { opacity: .5; }
.dimrow:hover { opacity: 1; }
.drow { display: grid; grid-template-columns: 180px minmax(0, 1fr); gap: 16px; align-items: start; padding: 4px 0 8px; }
.drow img { width: 180px; height: auto; border-radius: 8px; }
.fcards { display: none; }
.fcard { display: flex; flex-direction: column; gap: 10px; padding: 12px 0; border: 0; border-bottom: 1px solid var(--ln); background: none; text-align: left; cursor: pointer; width: 100%; font: inherit; color: var(--ink); }
.fchead { display: flex; align-items: center; gap: 8px; }
.fchead b { flex: 1; }
.fcfoot { display: flex; justify-content: space-between; gap: 8px; font-size: 11px; color: var(--mu); }
.fcfoot b { color: var(--ink); }
.trow { cursor: pointer; }
.rbar { overflow: visible; }
.rbar .rbox { position: absolute; top: -3px; bottom: -3px; background: transparent; outline: 1px solid var(--ink); z-index: 1; }
.rng { white-space: nowrap; width: 110px; }
.pick { flex: 1 1 220px; min-height: 40px; padding: 0 10px; border: 1px solid var(--ink); background: var(--sf); }
.mb { display: flex; flex-direction: column; gap: 4px; padding: 10px 0; border-bottom: 1px solid var(--ln); }
.mbhead { align-items: center; }
.mbbar { display: grid; grid-template-columns: minmax(0, 1fr) 44px; gap: 10px; align-items: center; margin: 4px 0 2px; }
.mbbar .num { text-align: right; }
.gstats { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 16px; }
@media (max-width: 600px) { .gstats { grid-template-columns: 1fr 1fr; } .gstats .big { font-size: 32px; } .dname { font-size: 30px; } }
.gstats .big { font-size: 40px; }
.gform { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px 20px; }
.gform .seg { flex-wrap: wrap; }
.trow:hover td { background: var(--chg); }
.w-i { width: 30px; }
.fwhat { display: block; }
.fnum { font-size: 15px; width: 70px; }
.fbarcell { min-width: 160px; }
.ftable td:last-child { width: 200px; }
.mhead { display: none; }
@media (max-width: 700px) {
  .side { display: none; }
  .tri-main { padding-top: 0; }
  .mhead { display: block; margin: 0 calc(-1 * clamp(16px, 3.4vw, 44px)); }
  .mban { position: relative; height: 180px; background-size: cover; background-position: center 30%; border-top: 5px solid; }
  .mban::after { content: ''; position: absolute; inset: 0; background: linear-gradient(180deg, rgba(0,0,0,.35), rgba(0,0,0,0) 35%, rgba(0,0,0,.75)); }
  .mback, .mupd { position: absolute; top: 10px; z-index: 1; color: #fff; text-decoration: none; font-size: 11px; }
  .mback { left: 14px; }
  .manb { padding: 10px 14px 0; }
  .mupd { right: 14px; border: 1px solid rgba(255,255,255,.7); padding: 4px 8px; }
  .mtitle { position: absolute; left: 14px; right: 14px; bottom: 12px; z-index: 1; color: #fff; }
  .mtitle .code { color: #fff; opacity: .85; font-size: 11px; }
  .mname { font-size: 28px; color: #fff; margin-top: 2px; }
  .mstats { display: grid; grid-template-columns: 1fr 1fr; border-bottom: 1px solid var(--ink); }
  .mstats > * { padding: 10px 14px; display: flex; flex-direction: column; gap: 2px; text-decoration: none; color: var(--ink); border-bottom: 1px solid var(--ln); }
  .mstats > :nth-child(odd) { border-right: 1px solid var(--ln); }
  .mstats > :nth-child(n+3) { border-bottom: 0; }
  .mstats b { font-size: 16px; }
  .mstats .code { font-size: 10px; }
  .ptabs { position: sticky; top: 0; z-index: 4; background: var(--bg); }
  .fdesk { display: none; }
  .fcards { display: block; }
  .sheet-bg { position: fixed; inset: 0; z-index: 30; background: rgba(20,20,20,.45); display: flex; align-items: flex-end; }
  .sheet { background: var(--bg); width: 100%; max-height: 82vh; overflow: auto; border-top: 1px solid var(--ink); padding: 10px 14px calc(20px + env(safe-area-inset-bottom)); }
  .sheet-head { position: sticky; top: -10px; background: var(--bg); padding: 6px 0; z-index: 1; align-items: center; }
  .drow { grid-template-columns: 1fr; }
}
@media (max-width: 900px) {
  .tri { grid-template-columns: 1fr; gap: 0; }
  .side { position: relative; top: 0; max-height: none; }
  .sart { aspect-ratio: 16 / 9; }
  .tri-main { padding-top: 8px; }
  .fbarcell { display: none; }
  .ftable th:nth-child(4) { display: none; }
  .rng, .ftable th:nth-child(5) { display: none; }
}
.inline { flex-direction: row; align-items: center; }
.three { grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr)); }
.role { display: grid; grid-template-columns: 96px minmax(0, 1fr) 88px; gap: 10px; align-items: center; font-size: 14px; }
.r { text-align: right; }
.curve { display: grid; grid-template-columns: repeat(8, minmax(0, 1fr)); gap: 6px; align-items: end; min-height: 160px; border-bottom: 1px solid var(--ink); }
.col { display: flex; flex-direction: column; align-items: center; justify-content: flex-end; gap: 4px; }
.colbar { width: 100%; background: var(--d-accent); min-height: 2px; }
.line { padding: 8px 0; border-bottom: 1px solid var(--ln); font-size: 14px; display: flex; flex-direction: column; gap: 2px; }
.cards-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 300px), 1fr)); gap: 0 28px; }
.cgroup { margin-top: 6px; }
.combo { border-bottom: 1px solid var(--ln); font-size: 14px; }
.combo summary { list-style: none; cursor: pointer; padding: 10px 0; display: grid; grid-template-columns: auto minmax(0, 1fr) auto; gap: 4px 12px; align-items: baseline; }
.combo summary::-webkit-details-marker { display: none; }
.combo summary .chip { grid-row: span 2; align-self: start; }
.combo summary .cres { grid-column: 2; color: var(--mu); }
.combo summary .lnk { grid-row: 1; grid-column: 3; white-space: nowrap; }
.combo[open] summary .lnk { visibility: hidden; }
.combo:hover .ccards { text-decoration: underline; }
.cbody { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 260px), 1fr)); gap: 12px 28px; padding: 4px 0 14px; border-left: 3px solid var(--d-accent); padding-left: 14px; margin-bottom: 10px; }
.cbody > p { grid-column: 1 / -1; }
.cbody > div { min-width: 0; }
.cmana { font-family: var(--code); font-weight: 700; overflow-wrap: anywhere; }
.clist, .csteps { margin: 4px 0 0; padding-left: 18px; display: flex; flex-direction: column; gap: 4px; }
@media (max-width: 600px) {
  .combo summary { grid-template-columns: minmax(0, 1fr); }
  .combo summary .chip, .combo summary .cres, .combo summary .lnk { grid-row: auto; grid-column: 1; }
}
.gallery { display: grid; grid-template-columns: repeat(auto-fill, minmax(118px, 1fr)); gap: 14px; }
.gcard { margin: 0; display: flex; flex-direction: column; gap: 4px; }
.gcard img, .gph { width: 100%; aspect-ratio: 146 / 204; border-radius: 4px; object-fit: cover; background: var(--chg); }
.gph { display: grid; place-items: center; text-align: center; padding: 8px; font-size: 12px; color: var(--mu); }
.gcard figcaption { line-height: 1.25; display: flex; gap: 4px; flex-wrap: wrap; align-items: center; }
.addcard { display: flex; gap: 8px; flex-wrap: wrap; }
.addcard input { flex: 1 1 220px; min-height: 44px; }
.outrow { display: flex; gap: 6px; align-items: center; margin-top: 4px; }
.precon { gap: 10px; }
.ownhits { flex: 1 1 100%; display: flex; flex-direction: column; border: 1px solid var(--ink); background: var(--card, var(--bg)); }
.ownhits > span { padding: 6px 10px 2px; }
.ownhit { display: flex; justify-content: space-between; gap: 12px; padding: 10px; border: 0; border-top: 1px solid var(--ln); background: none; text-align: left; cursor: pointer; font: inherit; color: inherit; }
.ownhit:hover, .ownhit:focus-visible { background: var(--chg); }
.pstats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
.pstats div { display: flex; flex-direction: column; gap: 2px; border-top: 2px solid var(--ink); padding-top: 6px; }
.pstats b { font-size: 22px; }
.psel { font: 13px var(--sans, inherit); padding: 6px 8px; min-height: 36px; max-width: 220px; }
.obtn { font: 700 12px/1 var(--code); border: 1px solid var(--ink); background: transparent; color: var(--ink); padding: 6px 9px; min-height: 30px; cursor: pointer; }
.obtn:hover { background: var(--ink); color: var(--bg); }
.obtn.danger { border-color: var(--wn); color: var(--wn); }
.obtn.danger:hover { background: var(--wn); color: #fff; }
.roles { display: inline-flex; flex-wrap: wrap; gap: 6px; align-items: center; }
.rchip { font-size: 13px; border: 1px solid var(--ln, #bbb); padding: 2px 7px; }
.sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
.good { color: var(--gd); }
.bad { color: var(--wn); }
.cards-grid .chip { white-space: normal; }
.keepbox { display: flex; flex-direction: column; gap: 6px; }
.keepbox input { min-height: 36px; }
.stepper { display: flex; align-items: center; gap: 10px; margin-top: 4px; }
.stepper .obtn { min-width: 36px; min-height: 36px; font-size: 18px; }
.stepper .num { min-width: 2ch; text-align: center; font-weight: 700; }
.gcard.zero img, .gcard.zero .gph { opacity: .45; }
.gopen { all: unset; display: block; cursor: zoom-in; border-radius: 8px; }
.gopen:focus-visible { outline: 3px solid var(--ac); outline-offset: 2px; }
.nameb { all: unset; cursor: zoom-in; text-decoration: underline dotted; text-underline-offset: 3px; }
.nameb:focus-visible { outline: 2px solid var(--ac); }
.gcl { display: flex; flex-direction: column; gap: 4px; margin-top: 4px; }
.gcl .tag { font-size: 10px; }
.hrow { padding: 4px 0; }
.hthumb { padding: 0; border: 0; background: none; cursor: pointer; display: block; }
.hthumb img { width: 36px; height: 50px; object-fit: cover; border-radius: 2px; display: block; }
.hnoimg { display: block; width: 36px; height: 50px; background: var(--ln); border-radius: 2px; }
.lchips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
.lchips .chip { cursor: pointer; border: 1px solid var(--ln); background: none; padding: 5px 9px; font: inherit; font-size: 13px; }
.lchips .chip.on { border-color: var(--ink); background: var(--ink); color: var(--bg); }
.lsum { display: flex; flex-wrap: wrap; gap: 8px 18px; }
.rchoice { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; padding: 10px 0 4px 12px; }
</style>
