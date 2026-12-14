<script setup lang="ts">
// Guía visual: de dónde salen los datos, qué calcula el análisis y cómo se arma cada sugerencia.
import { BRACKETS, BRACKET_RULES_AT, BRACKET_URL, GC_ADDED, GC_CATEGORIES, GC_REMOVED, bracketName } from '~/utils/brackets'
useHead({ title: 'Cómo funciona' })
const STEPS = [
  { n: '01', t: 'Datos', d: 'Scryfall (texto y funciones de cada carta), EDHREC (qué juegan los mazos de cada comandante), Commander Spellbook (combos), Card Kingdom (precios) y la colección cargada.' },
  { n: '02', t: 'Análisis del mazo', d: 'Funciones, base de maná, probabilidades y bracket, comparados con los mazos del mismo comandante.' },
  { n: '03', t: 'Sugerencias', d: 'Cambios «entra X, sale Y» que acercan el mazo a sus rangos sin empeorar ninguna función.' },
  { n: '04', t: 'Decisión', d: 'Cada sugerencia muestra números, fuente y motivo. Se aplica, se pospone o se descarta: la web no cambia nada sola.' },
]
const { data: decksData } = useFetch<any>('/api/decks', { server: false, lazy: true, default: () => ({ decks: [] }) })
const deckRows = computed<any[]>(() => (decksData.value?.decks ?? []).filter((d: any) => d.bracket != null))
const shortName = (n: string) => String(n ?? '').split(',')[0]!.split(' ')[0]
// Mazos cuya meta es cada bracket, para marcar la fila de la tabla
const metaBy = computed<Record<number, string>>(() => {
  const out: Record<number, string[]> = {}
  for (const d of decksData.value?.decks ?? []) if (d.targetBracket) (out[d.targetBracket] ??= []).push(shortName(d.name))
  return Object.fromEntries(Object.entries(out).map(([k, v]) => [k, v.join(' · ')]))
})
const metaNote = (d: any) => !d.targetBracket ? '' : d.bracket > d.targetBracket ? `sobre su meta B${d.targetBracket}` : 'dentro de su meta'
const ROLES = [['ramp', 'Ramp'], ['robo', 'Robo'], ['removal', 'Removal'], ['wipes', 'Wipes'], ['proteccion', 'Protección'], ['tutores', 'Tutores'], ['counters', 'Counters']]
</script>

<template>
  <main class="wrap guide">
    <header>
      <p class="code muted">Guía</p>
      <h1>Cómo funciona</h1>
      <p class="lead">Qué datos usa la web, qué calcula y cómo llega a cada sugerencia.</p>
    </header>

    <!-- 1 · Flujo -->
    <section class="card">
      <h2>El recorrido</h2>
      <ol class="flow">
        <li v-for="s in STEPS" :key="s.n"><span class="num fn">{{ s.n }}</span><b>{{ s.t }}</b><span class="small muted">{{ s.d }}</span></li>
      </ol>
      <p class="small muted">El análisis corre solo cada día a las 06:23 (Chile) y cuando se aprieta «Actualizar análisis».</p>
    </section>

    <!-- 2 · Funciones -->
    <section class="card">
      <h2>Funciones del mazo</h2>
      <div class="two">
        <div class="stack">
          <p>Cada carta cumple tareas: <span v-for="[k, l] in ROLES" :key="k" class="chip">{{ l }}</span></p>
          <p class="small muted">Salen de las etiquetas de Scryfall, afinadas leyendo el texto (por ejemplo, Robo cuenta solo si el dueño del mazo roba de verdad). Una función mal asignada se corrige en la pestaña Cartas.</p>
          <p class="small muted">El <b>rango</b> va del mínimo al máximo entre el promedio de los mazos del comandante en EDHREC y el promedio de cada estrategia elegida. El <b>típico</b> es el promedio general.</p>
        </div>
        <figure class="fig">
          <svg viewBox="0 0 420 150" role="img" aria-label="Ejemplo: Robo con 9 cartas, rango 10 a 15, típico 12">
            <text x="0" y="16" class="t">Robo · ejemplo</text>
            <rect x="0" y="40" width="420" height="22" fill="#D8D8D1" />
            <rect x="168" y="40" width="84" height="22" fill="#E4F2DF" stroke="#2FA52A" />
            <rect x="0" y="46" width="151" height="10" fill="#FF4A1C" />
            <line x1="202" y1="32" x2="202" y2="70" stroke="#141414" stroke-width="2" />
            <text x="168" y="88" class="s">rango 10–15</text>
            <text x="196" y="28" class="s">típico 12</text>
            <text x="0" y="88" class="s" fill="#FF4A1C">el mazo: 9 · faltan 1</text>
            <text x="0" y="122" class="s">0</text><text x="400" y="122" class="s">25</text>
          </svg>
          <figcaption class="small muted">Bajo el rango = falta · dentro = bien · sobre el rango = sobra.</figcaption>
        </figure>
      </div>
    </section>

    <!-- 3 · Base de maná -->
    <section class="card">
      <h2>Base de maná</h2>
      <div class="two">
        <div class="stack">
          <p class="formula">Tierras = 31,42 + 3,13 × coste medio − 0,28 × cartas baratas de ramp y robo</p>
          <p class="small muted">Fórmula de Frank Karsten para Commander. Si el comandante tiene un <b>motor de maná</b> (por ejemplo, un lotus al ganar vida), se restan tierras y el motor cuenta como ramp. Se configura en Estrategia → «Cómo funciona el mazo».</p>
          <p class="small muted"><b>Fuentes por color:</b> cuántas tierras y piedras dan cada color, frente a las necesarias para lanzar a tiempo, el 90 % de las veces, la carta más exigente de ese color.</p>
        </div>
        <figure class="fig">
          <svg viewBox="0 0 420 150" role="img" aria-label="Ejemplo: azul con 22 fuentes, con cambios 25, se necesitan 26">
            <text x="0" y="16" class="t">Azul · fuentes</text>
            <rect x="0" y="40" width="420" height="16" fill="#D8D8D1" />
            <rect x="0" y="40" width="300" height="16" fill="url(#rayas)" />
            <rect x="0" y="40" width="264" height="16" fill="#FF4A1C" />
            <line x1="312" y1="30" x2="312" y2="66" stroke="#141414" stroke-width="2" />
            <defs><pattern id="rayas" width="7" height="16" patternUnits="userSpaceOnUse"><rect width="4" height="16" fill="#1F3BFF" /></pattern></defs>
            <text x="0" y="84" class="s" fill="#FF4A1C">tiene 22</text><text x="230" y="84" class="s" fill="#1F3BFF">con cambios 25</text><text x="300" y="26" class="s">necesita 26</text>
            <text x="0" y="120" class="s">Los cambios propuestos son tierra por tierra:</text><text x="0" y="138" class="s">enderezadas primero, siempre giradas al final.</text>
          </svg>
        </figure>
      </div>
      <div class="tiers">
        <span><b style="color: var(--gd)">●</b> Entra enderezada</span><span><b style="color: var(--gd)">◐</b> Condición fácil (se cumple ≥ 80 % en turno 2)</span><span><b style="color: #C98A00">◐</b> Condición difícil</span><span><b style="color: var(--wn)">○</b> Siempre girada</span>
      </div>
    </section>

    <!-- 4 · Valor de una carta -->
    <section class="card">
      <h2>Valor de una carta en un mazo</h2>
      <p class="formula">valor = 0,25 × inclusión + 0,5 × sinergia + 0,6 × estrategia + 10 si activa al comandante + 8 si cumple una función</p>
      <div class="terms">
        <div><b>Inclusión</b><span class="small muted">% de mazos del comandante que la juegan (EDHREC). Pesa poco: popular no es lo mismo que buena en este mazo. Poco jugada o sin dato cuenta como 10.</span></div>
        <div><b>Sinergia</b><span class="small muted">Cuánto más se juega con este comandante que en general.</span></div>
        <div><b>Estrategia</b><span class="small muted">Uso en las estrategias elegidas o etiquetas del texto que calzan con ellas (gana vida, crea fichas…).</span></div>
        <div><b>Comandante</b><span class="small muted">+10 si dispara la habilidad del comandante.</span></div>
        <div><b>Función</b><span class="small muted">+8 si cumple alguna función (ramp, robo, removal, protección…).</span></div>
      </div>
    </section>

    <!-- 5 · Cómo nace una sugerencia -->
    <section class="card">
      <h2>Cómo nace una sugerencia</h2>
      <ol class="flow vert">
        <li><span class="num fn">1</span><b>Candidatas</b><span class="small muted">Copias libres de la colección, cartas de otros mazos del mismo perfil y, al final, cartas para comprar.</span></li>
        <li><span class="num fn">2</span><b>Qué sale</b><span class="small muted">La carta del mazo que menos aporta. Nunca una marcada «elegida a propósito».</span></li>
        <li><span class="num fn">3</span><b>Filtro de funciones</b><span class="small muted">Si el cambio deja alguna función más fuera de rango, se descarta. Si la carta viene de otro mazo, ese mazo tampoco puede quedar peor.</span></li>
        <li><span class="num fn">4</span><b>Filtro de bracket</b><span class="small muted">No sugiere Game Changers que rompan el bracket meta (Clash: hasta 3 y ninguno de maná rápido; High-Power: hasta 6, máximo 3 de maná rápido) ni combos de 2 cartas en Clash o menos.</span></li>
        <li><span class="num fn">5</span><b>Ganancia</b><span class="small muted formula-s">peso del mazo × (valor que entra − valor que sale + mejora del balance) · Principal pesa 3, Secundario 1 (los secundarios ordenados por prioridad: el primero 1,5 y el último 1). Una carta se mueve entre cualquier par de mazos si la ganancia del que la recibe supera lo que pierde el que la cede. «Destacado» solo cambia cómo se ve en Inicio; el peso lo da Principal o Secundario. En un mazo marcado como precon, las cartas de la lista oficial no se proponen para sacar</span></li>
      </ol>
      <div class="kinds">
        <span class="chip" style="color: var(--gd)">Falta</span><span class="small">cubre una función bajo el rango</span>
        <span class="chip" style="color: var(--ac)">Sobra</span><span class="small">baja una función sobre el rango</span>
        <span class="chip" style="color: var(--ac)">Mejora directa</span><span class="small">carta por carta: hace lo mismo y además es mejor (ver abajo)</span>
        <span class="chip">Mejora</span><span class="small">mejor carta en la misma función</span>
      </div>
    </section>

    <!-- 5b · Mejora directa -->
    <section class="card">
      <h2>Mejora directa</h2>
      <p class="small muted">Compara una carta del mazo con otra de la colección del mismo tipo: removal de un objetivo, contrahechizo, tutor, robo directo, piedra de maná o motor de robo por lanzar hechizos. Las criaturas con habilidades propias no se comparan: casi nunca hacen «lo mismo».</p>
      <div class="terms">
        <div><b>Hace todo lo que hace la otra</b><span class="small muted">Habilidad por habilidad: alcance, fuerza, destino, cantidad de maná o cartas.</span></div>
        <div><b>Sin desventajas nuevas</b><span class="small muted">Exiliar la biblioteca, sacrificarse, perder vida, descartar, ir al fondo, entrar girada, restricciones como «no artefacto».</span></div>
        <div><b>Se puede lanzar igual</b><span class="small muted">No cuesta más, no pide más símbolos de un color y no es más lenta (conjuro en vez de instantáneo).</span></div>
        <div><b>Medida en el mazo</b><span class="small muted">Un motor de robo se mide con cuántas cartas del mazo lo activan. Si con el comandante se juega mucho más la que sale, no se propone.</span></div>
      </div>
      <p class="small muted">Confianza <b>alta</b> cuando la diferencia es clara; <b>revisar</b> cuando conviene mirarla (van al final). «No es mejora» la saca para siempre y baja el puntaje de las parecidas.</p>
    </section>

    <!-- 5c · Mejora de tierra -->
    <section class="card">
      <h2>Mejora de tierra</h2>
      <p class="small muted">Tierra por tierra, sin cambiar la cantidad de tierras ni las funciones. Entra una tierra disponible (copia libre o de un mazo que puede cederla) que da más colores del mazo o entra antes, y sale la peor: primero una que siempre entra girada, si no una básica del color con más copias. Solo se proponen tierras que entran enderezadas o con condición fácil (por ejemplo, Canopy Vista con 10+ básicas en el mazo).</p>
    </section>

    <!-- 5d · Mecánicas -->
    <section class="card">
      <h2>Mecánicas clave</h2>
      <p class="small muted">En la pestaña Estrategia se eligen hasta 4 mecánicas del mazo (infectar, proliferar, fichas…). El análisis busca en Scryfall todas las cartas que existen con esa mecánica en los colores del mazo y las cruza con la colección: cuáles están en el mazo, cuáles se tienen en otro lado y cuáles comprar, de la más barata a la más cara.</p>
    </section>

    <!-- 5e · Plan -->
    <section class="card">
      <h2>Plan del mazo</h2>
      <p class="small muted">En la pestaña Estrategia se guarda cómo gana el mazo (veneno, combate, drenar…), qué pide el comandante, qué recursos gasta y cuáles cuida, y piezas protegidas. Con plan guardado: una carta suma si empuja ese reloj o una mecánica clave; si solo empuja otro reloj y no cumple una función, queda en «Filtradas por el plan» con su motivo. Gastar un recurso que el mazo gasta suma (+12) y gastar uno que cuida resta (−12): sacrificar es bueno en un mazo de sacrificio y malo en uno que cuida sus criaturas. Las cartas del reloj, de las mecánicas clave y las protegidas nunca se proponen para salir. EDHREC queda como apoyo. Si el mazo tiene motor de maná (perfil), las cartas con X suman +15 (+10 más si escalan: contadores, robo, fichas). Cada cambio muestra una confianza (fuerte, buena, dudosa) y se ordena por ganancia; cada carta que sale se usa una sola vez por mazo.</p>
    </section>

    <!-- 6 · Perfil -->
    <section class="card">
      <h2>Perfil de estrategia</h2>
      <p class="small muted">Lee el texto del comandante y detecta motores: maná extra (cuenta como ramp y baja las tierras recomendadas), robo propio (baja el mínimo de Robo) o «pocas tierras a propósito» (apaga el aviso). Se confirma o corrige en la pestaña Estrategia de cada mazo.</p>
    </section>

    <!-- Brackets: referencia oficial -->
    <section id="brackets" class="card">
      <div class="between" style="align-items: baseline; flex-wrap: wrap; gap: 8px">
        <h2>Brackets</h2>
        <span class="code small">Reglas oficiales al {{ BRACKET_RULES_AT }} · <a :href="BRACKET_URL" target="_blank" rel="noopener">Ver anuncio de Wizards ›</a></span>
      </div>
      <p class="small muted">Las brackets son expectativas para conversar antes de jugar, no reglas estrictas. La web usa esta tabla para calcular el bracket de cada mazo.</p>
      <div class="scroll"><table class="btable">
        <thead><tr><th>#</th><th>Bracket</th><th class="hide-sm">Turnos de preparación</th><th>Game Changers</th><th>Maná rápido</th><th>Combos de 2 cartas</th><th class="hide-sm">Turnos extra</th><th class="hide-sm">Tierras masivas</th></tr></thead>
        <tbody><tr v-for="b in BRACKETS" :key="b.n">
          <td class="num big">{{ b.n }}</td>
          <td><b>{{ b.name }}</b><span v-if="metaBy[b.n]" class="code small mk"> · {{ metaBy[b.n] }}</span></td>
          <td class="num hide-sm">{{ b.turns }}</td><td class="num">{{ b.gc }}</td><td class="num">{{ b.fast }}</td><td>{{ b.combos }}</td><td class="hide-sm">{{ b.extra }}</td><td class="hide-sm">{{ b.mld }}</td>
        </tr></tbody>
      </table></div>
      <div class="bcols">
        <div>
          <h3>Game Changers por categoría</h3>
          <div v-for="c in GC_CATEGORIES" :key="c.name" class="bcat">
            <b>{{ c.name }}</b>
            <span class="small"><span class="muted">{{ c.help }}</span> Ej.: {{ c.examples.join(', ') }}</span>
          </div>
        </div>
        <div>
          <h3>Cambios del {{ BRACKET_RULES_AT }}</h3>
          <div class="bbox">
            <p class="code small" style="color: var(--gd)">Entran a Game Changers · {{ GC_ADDED.length }}</p>
            <div class="chips"><span v-for="n in GC_ADDED" :key="n" class="chip" style="color: var(--gd)">{{ n }}</span></div>
            <p class="code small" style="color: var(--wn); margin-top: 12px">Salen · {{ GC_REMOVED.length }}</p>
            <div class="chips"><span v-for="n in GC_REMOVED" :key="n" class="chip" style="color: var(--wn)">{{ n }}</span></div>
            <ul class="small">
              <li><b>Desbaneadas:</b> Griselbrand y Sylvan Primordial (entran como Game Changers).</li>
              <li><b>Clash:</b> los combos de 2 cartas quedan fuera en cualquier turno (antes se permitían desde el turno 6).</li>
              <li><b>Turnos extra:</b> cuenta la intención; guía de máximo 1 carta por mazo.</li>
              <li><b>Sol Ring:</b> uno por mazo, no es Game Changer.</li>
            </ul>
          </div>
          <div v-if="deckRows.length" class="bbox plain">
            <p class="code small">Mazos del perfil</p>
            <table class="btable sm"><tbody><tr v-for="d in deckRows" :key="d.id">
              <td><NuxtLink :to="`/mazos/${d.id}`">{{ d.name.split(',')[0] }}</NuxtLink></td>
              <td class="num">B{{ d.bracket }} · {{ bracketName(d.bracket) }}</td>
              <td class="code small r" :style="{ color: d.targetBracket && d.bracket > d.targetBracket ? 'var(--wn)' : 'var(--gd)' }">{{ metaNote(d) }}</td>
            </tr></tbody></table>
          </div>
        </div>
      </div>
    </section>

    <!-- 7 · Lo que no hace -->
    <section class="card">
      <h2>Lo que la web no decide</h2>
      <ul class="small">
        <li>No cambia listas sin que se apriete «Aplicar».</li>
        <li>No empuja combos ni sugiere cartas descartadas con «no me gusta».</li>
        <li>No mide qué tan fuerte rinde un mazo en la mesa: compara con lo que juegan otros y con la estrategia elegida.</li>
      </ul>
    </section>
  </main>
</template>

<style scoped>
.lead { font-size: 18px; max-width: 60ch; }
.flow { list-style: none; padding: 0; margin: 0; display: grid; grid-template-columns: repeat(4, 1fr); gap: 0; counter-reset: x; }
.flow li { display: flex; flex-direction: column; gap: 6px; padding: 14px 18px 14px 0; border-top: 3px solid var(--ink); position: relative; }
.flow:not(.vert) li:not(:last-child)::after { content: '→'; position: absolute; right: 6px; top: 10px; font-weight: 700; }
.flow.vert { grid-template-columns: 1fr; }
.flow.vert li { border-top: 1px solid var(--ln); padding: 10px 0; display: grid; grid-template-columns: 36px 160px 1fr; align-items: baseline; }
.fn { color: var(--ac); font-size: 18px; }
.two { display: grid; grid-template-columns: 1fr 420px; gap: 36px; align-items: start; }
.fig { margin: 0; }
.fig svg { width: 100%; height: auto; }
.fig .t { font: 700 12px var(--code); text-transform: uppercase; letter-spacing: .05em; fill: var(--ink); }
.fig .s { font: 700 11px var(--code); fill: var(--mu); }
.formula { font-family: var(--code); font-weight: 700; font-size: 15px; border-left: 3px solid var(--ac); padding: 8px 12px; background: var(--sf); margin: 0; }
.formula-s { font-family: var(--code); }
.terms { display: grid; grid-template-columns: repeat(4, 1fr); gap: 18px; }
.terms > div { display: flex; flex-direction: column; gap: 4px; border-top: 1px solid var(--ln); padding-top: 8px; }
.tiers { display: flex; gap: 20px; flex-wrap: wrap; font-size: 13px; }
.btable { width: 100%; border-collapse: collapse; font-size: 14px; }
.btable th { font: 700 11px var(--code); text-transform: uppercase; letter-spacing: .05em; color: var(--mu); text-align: left; padding: 0 10px 6px 0; border-bottom: 1px solid var(--ink); }
.btable td { padding: 8px 10px 8px 0; border-bottom: 1px solid var(--ln); }
.btable.sm { font-size: 13px; } .btable .r { text-align: right; }
.btable .big { font-size: 20px; } .mk { color: var(--ac); }
.bcols { display: grid; grid-template-columns: 1fr 1fr; gap: 36px; margin-top: 18px; }
.bcols h3 { margin: 0 0 8px; }
.bcat { display: grid; grid-template-columns: 190px 1fr; gap: 12px; border-top: 1px solid var(--ln); padding: 8px 0; }
.bbox { border: 1px solid var(--ink); background: var(--sf); padding: 12px 14px; }
.bbox.plain { background: none; margin-top: 12px; }
.bbox .chips { display: flex; gap: 5px; flex-wrap: wrap; margin-top: 6px; }
.kinds { display: grid; grid-template-columns: auto 1fr; gap: 8px 12px; align-items: center; margin-top: 8px; justify-items: start; }
@media (max-width: 800px) {
  .flow { grid-template-columns: 1fr; }
  .flow:not(.vert) li::after { display: none; }
  .flow.vert li { grid-template-columns: 30px 1fr; }
  .flow.vert li > :last-child { grid-column: 2; }
  .two { grid-template-columns: 1fr; }
  .terms { grid-template-columns: 1fr 1fr; }
  .bcols { grid-template-columns: 1fr; }
  .bcat { grid-template-columns: 1fr; gap: 2px; }
}
</style>
