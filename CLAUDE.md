# Contexto para Claude

Lee esto antes de trabajar en el repo. Resume decisiones tomadas con la dueña del proyecto; el README explica cómo está armado.

## Quién y para qué

- Dueña: jugadora chilena de Commander (MTG). Escribe en español; responde en **español de Chile, corto y directo**. No lee respuestas largas: lo esencial primero, sin repetir pasos.
- Quiere hacer **lo mínimo posible a mano**: haz tú el trabajo (git, deploy, workflows) y avísale solo lo que necesita saber.
- Pide **propuesta antes de cambios grandes** ("no te adelantes"). Las preguntas van en el chat, nunca dentro de documentos.
- **Textos de la web en tono neutro o en función del mazo** («Falta Robo», «el mazo tiene…»), nunca «tú/tu/te»: la usan varias personas.
- La web es una **herramienta de datos, no decide por ella**. Ella juega y decide; su criterio y sus gustos mandan. Cada recomendación muestra números, fuente y motivo. "Si una carta tiene 100 % pero no me gusta, no me interesa."

## Producción

- Web: https://mtg-commander.parsiomnium.workers.dev (Nuxt 4 en Cloudflare Workers + D1, base `mtg`).
- Repo: github.com/parsiomnium/mtg-commander, rama `main`. Push a `main` publica (workflow Publicar web: migraciones + deploy).
- Job diario en GitHub Actions (`daily.yml`, 09:23 UTC = 06:23 Chile). Se corre a pedido con `gh api -X POST repos/parsiomnium/mtg-commander/actions/workflows/daily.yml/dispatches -f ref=main -f 'inputs[seed]=false'`.
- Secretos solo en GitHub Secrets y en el secret del Worker. **Nunca** pedir ni pegar tokens en el chat ni commitear secretos.
- Clave de edición de la web: la creó ella; Claude no escribe contraseñas en formularios.

## Límites de Cloudflare D1 — importante

- Desde el 9-12-2026 está en **Workers Paid** (25.000 M filas leídas y 50 M escritas al mes incluidas). Ella pidió: «asegúrate que nunca nos pasemos de ese límite». Igual se cuida lectura/escritura (índices, páginas de 50).
- Antes (plan gratis): 100.000 filas escritas y 5.000.000 leídas **por día**. El 6-12-2026 se pasó el límite de escritura por reescribir todo en cada corrida.
- Reglas: escribir solo lo que cambió (`Pipeline.write_diff`); estrategias y sal una vez por semana; nunca `DELETE` + reinsertar tablas grandes; evitar `UPDATE` por carta que recorran tablas enteras.
- El job tiene tope de 30.000 filas escritas por corrida (`db.WRITE_BUDGET`) y registra en su log "Filas D1 en esta corrida". Una corrida normal escribe ~400–1.000 y lee ~150.000.
- Máximo 100 parámetros por consulta en D1.

## Decisiones del producto

- **Mazos:** 13. Niveles solo **Principal** y **Secundario**. Cualquier mazo cede a cualquier otro si la ganancia neta (pesada: Principal ×3) es positiva (dic 2026).
- **Bracket oficial** (criterios oficiales). El selector «lo juego en» se quitó de la web (10-12-2026); el valor guardado (`bracket_override`, Kwia e Ingris = 3) aún lo usa el motor para filtrar Game Changers.
- **No empujar combos** (no le gustan). Sí le gustan tutores y turnos extra. El plan de bracket es seleccionable (2, 3 o 4).
- **Tamaño real respetado:** Ingris tiene 110 cartas; las cartas para llegar a 100 son solo información (desplegable en "Avisos").
- **Sugerencias:** "agregar X al mazo B, sale Y". De dónde sacar X: copia libre conocida → si no se sabe, preguntar una vez "¿tienes otra copia?" y recordar → si no, mostrar "comprar" (Card Kingdom en CLP) y "mover desde mazo A" (ganancia neta) lado a lado; decide ella. Nunca asumir que una carta se mueve sola.
- **Estrategias** (temas de EDHREC): se eligen por mazo; sus datos van en **columna aparte**, al lado de los generales. No se mezclan ni cambian el puntaje.
- **"No me gusta"**: la carta no vuelve a sugerirse en ningún mazo; se deshace en Ajustes.
- **Bitácora** libre por mazo y motivos de cambio: se muestran junto a las sugerencias, no cambian el puntaje.
- Motor: `encaje = 0,5·inclusión + 0,5·sinergia + 20·déficit`; pesos de nivel 3 (Principal) y 1 (Secundario).

## Diseño (v4 "ficha técnica", aprobado)

- Papel gris #EDEDE7, tinta #141414, líneas finas, datos en tablas. **Sin cajas con sombra ni elementos girados** (la v3 neobrutal fue rechazada por perder usabilidad).
- Una tinta por mazo según su identidad de color; azul #1F3BFF = acción; naranjo #FF4A1C = aviso.
- Letras: Archivo ancha en mayúsculas para títulos; **Courier Prime** para códigos y números (la eligió ella); Archivo normal para leer.
- Detalles que le gustan: códigos tipo `KWIA-001 / WG`, código de barras chico, íconos pixel de funciones. La terminal (negro con verde lima) solo para el registro del job.
- Arte del comandante como parte del diseño; valor de la colección **discreto**; en la página solo el logo (emblema). Nombre del proyecto: **Manálisis** (maná + análisis), solo en la pestaña del navegador junto al logo como ícono.
- Debe verse bien en celular **sin cambiar el escritorio**: columnas secundarias con `.hide-sm`. Revisar con el workflow **Capturas** (publica PNG en la rama `capturas`; `git clone -b capturas`).
- Canvas de diseño y propuestas: artifact "Propuesta visual: analizador de mazos Commander" (slug 3d7303aa-12c1-46b4-bbad-4f423f50d60a; páginas v1–v5, Colección, Colección ordenada, Fuentes de maná). Generadores en `design/v4gen/*.py` fuera del repo: si no están, se rehacen.

## Herramientas en el repo

- `capturas.yml`: capturas de la web en celular y escritorio → rama `capturas`.
- `sondeo.yml` + `tools/sondeo.py`: ver la forma real de respuestas de fuentes externas (el shell de Claude no tiene red a esos sitios).
- `tokens.yml` / `python -m mtgjob tokens`: fichas de cada mazo en formato Moxfield → rama `tokens`.
- Pruebas: `cd job && python3 -m pytest -q tests` y `cd web && node --test tests/*.test.ts`.

## Fuentes

Scryfall (cartas, etiquetas de función), EDHREC JSON no oficial (inclusión, sinergia, estrategias, sal, cartas nuevas), Commander Spellbook (combos con pasos), Card Kingdom (precios, impresión más barata con stock, foil o no; NM o EX), mindicador.cl (dólar).

## Pendiente / ideas

- Aprender de los motivos de descarte de sugerencias (idea aprobada, no hecha).
- Lotes de fotos: cartas al revés o cortadas en el borde no se cargan; ella manda esas páginas de nuevo.

- Lift de EDHREC: mostrarlo cuando EDHREC lo active en las páginas de comandante (hoy solo en páginas de carta).
- Pasos de combos quedan en inglés (como los publica Commander Spellbook).

## Perfiles (migración 0006) — reemplazado el 19-12-2026, ver «Dos perfiles» abajo
- Máximo 5 personas (`users`). Todo es público: cualquiera mira cualquier perfil (selector arriba, cookie `mtg_ver` o `?u=slug`). Cada persona edita solo lo suyo.
- Jaz = usuario 1, administradora (invita desde Ajustes → enlace `/invitacion?t=…` que ella envía; ajustes del motor y corrección de funciones de cartas son globales y solo suyos).
- Por persona: `decks.user_id`, `inventory`, `wishlist`, `card_prefs` (clave `user_id, card_name`). Slugs de otras personas llevan prefijo `u{id}-`.
- Sesión: cookie `mtg_sesion` = `id.firma` (firma derivada del hash de la clave). `requireAdmin` = hay sesión; `requireDeckOwner`, `requireOwner`.
- Job: un motor por persona (las cartas solo se mueven entre mazos de la misma persona). Datos de cartas, precios, EDHREC y combos son compartidos.

## Análisis a pedido
- Botón «Actualizar análisis» (mazo y Sugerencias) → `POST /api/admin/analyze` guarda `settings.analysis_requested`.
- Workflow `pedidos.yml` cada 5 min corre `python -m mtgjob pendiente`; si hay pedido más nuevo que el último job, corre el job completo. `concurrency: job-mtg` evita dos jobs a la vez.
- Listas: nombres alternativos (Avatar, Godzilla) se traducen con edición+número (`parseAndResolve`).

## Motor de sugerencias (v2)
- Valor de carta = 0,5·inclusión + 0,5·sinergia + 0,3·estrategia + 10 si activa al comandante. Sin dato EDHREC = inclusión neutra 10 (no 0).
- Estrategia: uso en las estrategias elegidas (EDHREC) o etiquetas por texto (`job/mtgjob/tags.py`) que calzan con los nombres de estrategia o la nota escrita.
- Intercambio entra/sale evaluado con rangos de funciones (min–máx entre promedio general y estrategias): P = fuera de rango + 0,25·|n − típico|. Se descarta si deja alguna función más fuera de rango. Mazo donante igual (si queda fuera de rango, no se ofrece mover).
- 2 alternativas extra para sacar; explicación en `detail.explain`. `deck_keeps` («la elegí a propósito») nunca sale.
- Insight `picks` = «Tus elecciones propias» (cartas <10 % o sin dato, con veredicto).

## Colección y carga desde fotos (migración 0009)
- `/coleccion`: pestañas (libres, en mazos, todas, repetidas, le sirven, historial), filtros color/función/orden y 50 por página; todo en la URL.
- Fotos: ella manda fotos en el chat → Claude lee las cartas y sube `lotes/lote-NNN.json` (formato en `job/mtgjob/lotes.py`) → workflow «Lotes de colección» crea el lote **pendiente** (y trae datos de Scryfall) → ella revisa en `/lotes/<id>` y aprieta «Agregar». Se puede deshacer.
- Agregar = un `db.batch` con INSERT agrupados (16 cartas por sentencia) + 1 fila en `collection_log`; luego pide análisis.
- Nombres de reglas en `name`; si la foto muestra un nombre alternativo, ponerlo en `raw` y marcar `status: "duda"` con `options`.

## Cambios de maná (Avisos del mazo)
- `web/server/utils/manaplan.ts`, calculado al abrir el mazo (siempre al día). Si faltan tierras (bajo Karsten − 1) o fuentes de un color (déficit ≤ 6, igual que la vista), propone **cambios, no agregados**.
- Faltan tierras: entra una tierra, sale un hechizo de una función **sobre el rango** (nunca `deck_keeps`). Faltan fuentes: tierra por tierra (sale primero lo siempre girado y básicas de colores que sobran; nunca baja un color corto) + 1 ramp por ramp con copia libre.
- Nivel de tierra por texto: 1 enderezada · 2 condición fácil (shock, slow, check ≥ 80 % en turno 2) · 3 difícil (fast, reveal) · 4 siempre girada (al final, atenuada). Preferencia ella: enderezadas primero.
- Candidatas: copias libres → básicas → tierras de EDHREC del comandante (Compras). «Aplicar» = `POST /api/admin/decks/[id]/swap` (edita la lista o manda a Compras).
- Avisos va después de Probabilidades/Bracket. Barras de Base de maná muestran rayado el efecto de los cambios.
- Toda carta nombrada debe abrir su ficha: `<CardLink name>` + modal global en el layout (`useCardView`).

## Perfil de estrategia y mejora directa (migración 0010)
- `decks.profile` (JSON; NULL = detectado del texto del comandante): motor de maná (cuenta como N ramp y resta N tierras recomendadas), motor de robo (baja el mínimo de Robo), «pocas tierras a propósito» (apaga el aviso). Kwia: lotus al ganar vida, una vez por turno → 4 ramp, −3 tierras (editable en Estrategia). Misma lógica en `web/server/utils/profile.ts` y `job/mtgjob/profile.py`.
- Con motor de maná y tierras suficientes, Avisos muestra «Te sobra maná: en qué gastarlo» (cartas con X, libres primero).
- Mejora directa (`job/mtgjob/direct.py`, migración 0012): solo tipos comparables (removal de un objetivo, contrahechizo, tutor, robo directo, piedra de maná, motor «whenever you cast X spell… draw»). Comparador por tipo + habilidad por habilidad (toda habilidad extra de la que sale debe estar en la nueva) + lista de desventajas + restricciones + pips por color + velocidad. Motores: cuenta disparadores en el mazo. Se descarta si EDHREC juega la que sale ≥ 2× (y ≥ 5 %). Confianza alta/revisar. Botón «No es mejora» → `direct_rejects` (par vetado; −8 por rechazo del mismo tipo). Hasta 4 por mazo, fuera del tope general.

## Guía y perfiles
- `/como-funciona`: guía visual de datos, cálculos y sugerencias (enlace arriba y en Ajustes). Mantenerla al día si cambia un cálculo.
- 10-12-2026: Lathliss (11) y Quintorius (12) pasaron al perfil de Kshu (migración 0011).

## Compras y fichas (dic 2026)
- `<CardTile>` ya no tiene «Qué hace»: imagen y nombre abren la ficha global (`useCardView`), con `list` para navegar entre cartas.
- Pestaña EDHREC del mazo: botón «+ Compras» en «Muy jugadas…» (`/api/admin/wishlist` con deckId); muestra «✓ En compras».
- Lista de compras con estado (migración 0013: `wishlist.status` pendiente/comprada/en_camino/llego + `status_at`). Arriba «Falta comprar» (solo pendientes) y conteo por estado; orden por estado.
- Rediseño (13-12-2026): `/compras` agrupada por mazo («Falta $X» y «Faltan N para 100»), estado como 4 pasos clicables, barra de precio relativa, miniatura de cada carta. Filtros de color y tipo (varios a la vez), mazo y búsqueda; todo en la URL (`estado`, `orden`, `color`, `tipo`, `mazo`, `q`). Lógica en `web/app/utils/compras.ts` con pruebas. Diseño en el canvas, página «Propuesta: Compras». Sección «Cartas nuevas» quitada de Compras e Inicio (13-12-2026, pedido de Jaz); `/api/news` sigue dando las bajadas de precio.

## Prioridad de secundarios (dic 2026)
- `decks.priority` (migración 0014; 1 = más prioridad, NULL = sin orden). Inicio → «Ordenar prioridad» (↑↓, `POST /api/admin/decks/order`), columna «Prio.» y orden por defecto.
- Motor: peso secundario × (1 + 0,5·(k−1−pos)/(k−1)) → primero ×1,5, último ×1, sin orden ×1. `_can_donate` permite todo; decide la ganancia neta. Cada mazo tiene su top 3 asegurado antes del tope de 60 (`SURE_PER_DECK`).

## Mejora de tierra (dic 2026)
- `Engine.land_upgrades` + `job/mtgjob/lands.py` (tier igual a `landTier` de manaplan.ts; «two or more basic lands» = tier 2 con ≥10 básicas). Kind `tierra`, prioridad 2, hasta 3 por mazo, fuera del tope general como las directas.
- Entra: tierra disponible (copia libre o donante permitido), ≥2 colores del mazo, tier ≤ 2, sin desventajas (`lands.bad`). Sale: no básica «simple» (`lands.plain`: solo maná, entra girada, gana 1 vida, ciclo; utilitarias nunca) peor (tier/colores) o la básica del color con más copias (≥4). Puntaje 8×colores extra + 6×entra antes. «No es mejora» la veta (direct_rejects). Opciones de qué sale (alternatives, siempre con una básica). Donante (`_land_donors`): recibe una básica (`basic_back`, la aplica el API) y pierde 8×(colores−1) − 6×(tier−1), no EDHREC. Log «tierra ·» en el job explica las que no salen.

## Precons, destacados y fórmula (dic 2026)
- Migración 0016: `decks.featured` (grande en Inicio; separado de `tier`, que da el peso), Oloro pasa a Principal no destacado; `decks.precon` + `precon_index`/`precon_lists` (MTGJSON DeckList.json y decks/<file>.json, `Pipeline.sync_precons`, índice cada 7 días). Las cartas del precon van a `kept` en el motor. Pestaña Cartas: bloque Precon (buscar, comparar, «Volver a poner» con swap src='precon'). `GET /api/precons?q=`.
- Fórmula: inclusión 0,25 (antes 0,5), estrategia 0,6 (antes 0,3), +8 si cumple una función (`weight_role`), piso de inclusión 10 % también para cartas con dato bajo. Candidatas sin EDHREC entran si tienen función, estrategia o activan al comandante.
- `tools/analisis.py` + workflow «Informe de mazos»: informe de solo lectura en el log.

## Mecánicas clave (dic 2026)
- Migración 0018: `deck_mechanics` (hasta 4 por mazo) y `mech_cards` (cartas de Scryfall por mecánica e identidad, cada 7 días, `Pipeline.sync_mechanics`, orden EDHREC). Catálogo en `job/mtgjob/mechanics.json` = `web/server/utils/mechanics-catalog.json` (mantener iguales).
- Web: `<MechanicsPanel>` en la pestaña Estrategia («Mover acá» desde otro mazo, que queda con el espacio libre, o «Usar acá» una copia libre: `POST /api/admin/decks/[id]/move-in`); `GET /api/decks/[id]/mechanics` cruza con mazo/libres/otros mazos/compras; PATCH del mazo con `mechanics` pide análisis. Ingris quedó con infectar, proliferar y veneno.

## Objetivos y redistribución (dic 2026)
- Migración 0022: `decks.role` (prioridad | proyecto | donante | intocable), `target_bracket`, `max_card_usd`; tabla `redistribution`.
  Jaz: Kwia/Ingris/Oloro prioridad B3; Captain prioridad con tope US$10 (CK más barata, semanal del Gato Arcano); Lathril proyecto B4; resto donante.
- Motor: peso prioridad = Principal (3), proyecto 2; donante pierde ×0,25 y puede quedar fuera de rango; intocable no cede.
  `Deck.bracket` = bracket meta si existe (guarda de GC y combos). `_over_budget` filtra candidatas sobre el tope.
- `Engine.redistribution()` usa todas las candidatas de `suggest()` (`pool_all`) → mejor destino por carta (libre o donante permitido).
  Página `/redistribuir` (link desde Sugerencias) aplica con `move-in`. 5 opciones de salida por carta (`OUT_OPTIONS`); el reparto usa cada carta que sale una sola vez por mazo.
- Mazo: selects Rol / Bracket meta / Tope US$ y aviso de cartas sobre el tope.

## Plan del mazo y Sugerencias por mazo (12-12-2026)
- Migración 0023: `decks.plan` JSON `{wins, wants, spends, protects, protected}` (claves en `job/mtgjob/plan.py` = `web/server/utils/plan.ts`). NULL = propuesta automática (no la usa el motor). Ingris guardado: veneno, pide ataque, gasta −1/−1, cuida criaturas.
- Motor con plan: `plan.fit` suma 25 si empuja el reloj, 15 por mecánica clave, ±12 por recurso gastado/cuidado; carta sin reloj/mecánica/función/comandante → `engine.filtered` (deck_insights `plan_filtered`, «Filtradas por el plan»). «Activa al comandante» = `wants` exacto. Piezas del plan no salen (`plan.piece`). Desventajas de `direct.py` que el plan gasta se ignoran. `strategy_tags` del plan mandan sobre las de EDHREC.
- Orden por ganancia (no por tipo); cada carta que sale se usa una vez por mazo en `suggest()`. Cada sugerencia trae `conf` (fuerte/buena/dudosa), `reasons` y `reasons_out` ({text, ok}).
- Web: `<PlanEditor>` en Estrategia; `/sugerencias` = pestañas por mazo (prioridad/proyecto; resto en «otros»), franja del plan, una línea por cambio, detalle al abrir, plegables «Para comprar» (MechanicsPanel) y «Filtradas por el plan». Diseño en el canvas, página «Propuesta: Sugerencias con plan del mazo».
- Precon e historial (12-12-2026): cartas de un precon del comandante (`precon_lists.commanders`) → `precon_echo`: su % y sinergia de EDHREC no cuentan (EDHREC = casi todo el precon). Cartas que salieron del mazo (`changes` direction out) no se vuelven a sugerir solas → «Filtradas» con fecha. Pedido por Jaz tras ver Captain (le devolvía cartas del precon que sacó a propósito).
- Comandante de tipo (12-12-2026): `Deck.tribe` desde el texto («another Hero you control», «Hero spells you cast»). Con tipo, «activa al comandante» = la carta es de ese tipo (o changeling); fichas/contadores sueltos no cuentan. El descuento de precon solo aplica a cartas que entrarían, no a las del mazo.
- Sumidero de maná (12-12-2026): con motor de maná (`ramp_bonus`), cartas con {X} en coste o habilidad +15, +10 si escalan (`Engine._sink`). Pedido para las hidras X de Zimone en Kwia. Tope 20 sugerencias por mazo (150 en total). «you gain life and/equal» cuenta como ganar vida. Informe `salidas:Destino:Origen` evalúa cartas que salieron de un mazo.
- Tierras con nombre distinto y landfall (12-12-2026): `Deck.name_lands` (texto del comandante «differently named lands», Spock) y `Deck.landfall` (texto, estrategia Landfall o mecánica tierras). `Engine._name_lands`: sale la básica con más copias (si quedan >8 básicas), entra tierra de nombre nuevo (+10) o fetch (+8 en landfall, `_FETCH`), +4 si da 2 colores. El donante con `name_lands`/landfall pierde 10/8 al ceder una no básica. Hasta 5 mejoras de tierra en esos mazos.
- Ajustes 13-12-2026: «Daño de combate» suma +25 solo si potencia/evasión/doble golpe/combate extra; criaturas y fichas solo evitan el filtro (`plan.combat_ok`). Veneno: criatura sin infectar y sin función = filtrada. −1/−1 a propias o a todas = gasta criaturas propias. Food = ganar vida. `Engine._activates`: en mazos de tipo (Hero, Elf; plural «Elves you control») sus miembros y el apoyo de tipo («choose a creature type») no salen; con plan, lo que cumple lo que pide el comandante (salvo «ataque») no sale. Nombres de doble cara una sola vez. Lathril: Cultivate, Farseek, Beast Within protegidas (migración 0024).
- 13-12 (2): en plan de combate los remates grandes cuentan como plan y no salen; «double the power» es combate. Mazo de tipo con plan: criatura que no es del tipo y sin función fuerte = filtrada. Veneno: Ramp sola no salva a una criatura sin infectar. Cartas con ≥60 % en EDHREC del comandante no salen (`STAPLE_INCL`, salvo eco de precon). Informe `carta:Mazo:Carta`.

## Sin sección Sugerencias (13-12-2026)
- Jaz sacó la sección Sugerencias de la web (no le sirve; el análisis lo hace Claude en el chat). Se quitaron el enlace del menú y las páginas `/sugerencias` y `/redistribuir`. **El apartado Mazos conserva toda su información** (no quitar nada de ahí: avisos, estrategia, plan, mecánicas, EDHREC). API y motor del job quedan como estaban.
- Eliminar mazo (13-12-2026): botón «Eliminar mazo» en la ficha (fila de Rol/Bracket/Tope), confirmación en dos pasos; `DELETE /api/admin/decks/[id]` (cascada de las tablas con `deck_id`; las cartas quedan libres; pide análisis).
- Editar mazo por chat (13-12-2026): workflow «Editar mazo» (`mazo.yml`, `python -m mtgjob mazo --mazo X --entra … --sale …`, `job/mtgjob/mazo_editar.py`): mismo efecto que la web (versión nueva, `changes`, inventario) y pide análisis. Informes nuevos en `tools/analisis.py`: `tengo:A|B` (propiedad y encaje) y `probar:Mazo:Cmd1|Cmd2` (comandantes alternativos).
- Compras → colección (13-12-2026, migración 0026 `wishlist.collected_at`): en `/compras`, una carta «Llegó» muestra «Agregar a la colección» (suma 1 copia libre, registro en Historial, pide análisis) y luego «✓ En la colección». Volver a un estado anterior lo reinicia. Desde el chat: workflow Estado de compras con estado `coleccion`.

## Brackets 14-12-2026 (anuncio oficial)
- Nombres: 1 Exhibition, 2 Battlecruiser, 3 Clash, 4 High-Power, 5 Unlimited. Clash: hasta 3 Game Changers, ninguno de maná rápido permanente, sin combos de 2 cartas en ningún turno. High-Power: hasta 6, máx. 3 de maná rápido. Turnos extra: guía máx. 1 hasta Clash. Sol Ring nunca es Game Changer.
- `job/mtgjob/gamechangers.py` = `web/app/utils/brackets.ts` (+ `web/server/utils/gamechangers.ts`): altas/bajas de Game Changers (mandan sobre Scryfall), maná rápido, categorías, límites. `analysis.bracket` devuelve `name` y `categories`; el motor usa `Engine._gc_fits`. Referencia visual en `/como-funciona#brackets`; pestaña Bracket del mazo con nombre, categorías y aviso si supera la meta. Diseño en el canvas, página «Propuesta: Brackets 14-12-2026».
- 18-12-2026 (pedido de Jaz): se quitaron de Análisis las secciones «Llevarlo a bracket» y «Combos (Commander Spellbook)» (los datos siguen en el API). Historial del mazo con miniatura de cada carta que entra/sale (abre la ficha global). En Funciones (RoleOptions) tocar una carta abre la ficha global (no se despliega). La ficha global (`CardByName`) tiene «+ Compras» / «✓ En compras» (`/api/cards/info` devuelve `wishlist`).
- Funciones → opciones (18-12-2026): dos pestañas, «En tu colección» (cartas propias libres o en otros mazos con esa función y colores, estén o no en EDHREC; libres primero; botón «Usar acá»/«Mover acá» que elige qué sale, vía `move-in` con `reason`) y «Para comprar» (EDHREC, sin las que se tienen). API `options` devuelve `collection`.
- Base de maná y partidas (18-12-2026): meta de «a tiempo» por mazo (`profile.mana_target`, 75 % por defecto) y mulligans (`profile.mulligans`, 2): `probWithMulligans` (mulligan si la mano de 7 no trae el color). Funciones: elección propia por función en el perfil (`profile.roles`: `none` = no se juega, `min` = mínimo propio), en la web (rangos) y en el job (`profile.apply_roles`). Partidas: «¿Qué faltó?» (migración 0027 `games.lacked`, `feedback`), resumen en Partidas y «faltó en X de N» junto a Funciones y Base de maná (solo informativo).
- Cartas → «Presupuesto» (18-12-2026): budget si todas las cartas (sin básicas) valen ≤ US$10 en CK (impresión más barata); si no, lista de las que pasan con US$/CLP.
- Precon en Funciones (18-12-2026): si el comandante tiene precon (`decks.precon` o `precon_lists.commanders`), se estima qué parte de los mazos de EDHREC es el precon (cuartil bajo de la inclusión de sus cartas no tierra) y se saca de los promedios general y de estrategias: (prom − share×precon)/(1−share). Web `utils/preconAdjust.ts` (nota «Corregido por precon» y columna precon/sin corregir) = job `precon_adjust.py` (rangos del motor).

## Revisión de Claude (19-12-2026)
- Dos capas: la web solo mide con fórmulas (funciones, curva, maná, bracket, presupuesto, partidas). Qué sacar/meter lo escribe Claude: sección dentro de «Avisos», al final de Análisis (`components/ClaudeReview.vue`, filas cortas Salen/Cambios/Entran, «Se quedan» = items nota con `in`, preguntas con `options` respondidas con un toque en `reviews.answers`, «Aplicar las libres»). Se quitaron de Avisos las «cartas para sacar» y los cambios de maná sugeridos.
- Tablas (0028): `reviews`, `review_items` (cambio/sale/entra/nota; src libre|compra|mazo:<id>|basica; status pendiente/aplicada/rechazada/en_compras; answer), `review_requests` (botón «Pedir revisión»).
- Flujo de Claude: 1) `contexto.yml` con mazo=pendientes (pedidos y novedades) o mazo=<id> (lista con texto y EDHREC, historial, partidas, bitácora, revisiones y rechazos previos, colección libre, muy jugadas). 2) Escribir `revisiones/mazo-<id>-<AAAAMMDD>.json` ({deck, summary, questions, items:[{kind,in,out,src,short,reason}], replaces opcional + git rm del archivo reemplazado) y hacer push: `revisiones.yml` la carga y cierra los pedidos.
- Reglas al revisar: entender qué hace cada carta con el comandante y la estrategia (no sacar por % de EDHREC), respetar FIJAS, «no lo juego», rechazos previos y cartas que no le gustan; priorizar colección libre; textos en tono neutro, sin «tú».
- Tarea programada «Revisiones de mazos (Manálisis)» (16:47 y 22:47 Santiago): atiende los pedidos del botón; los domingos también revisa mazos con novedades (máx. 3).
- Áreas (0030): cada punto lleva `area` (función, `mana` o `tierras`); la web muestra esos puntos también al abrir una función en Funciones (arriba, «Recomendación de Claude»; la lista de la web queda plegada como «datos») y bajo Base de maná. Sin punto para esa área: «Pedir a Claude». Ampliar una revisión sin perder respuestas: archivo con `extends` + `set_area`.
- `replaces` acepta una lista: una revisión completa nueva reemplaza todas las anteriores del mazo (y se hace `git rm` de esos archivos).
- Puntos aplicados, en Compras o con «No» tienen «Deshacer» (aplicada: revierte la lista; en Compras: la saca de Compras). Cada fila muestra «Por qué ▾». El «short» debe ser balanceado: lo que aporta y lo que cuesta (pedido de Jaz: Sylvan Offering también crea elfos).

## Dos perfiles, sin clave (19-12-2026)
- Solo Jaz (id 1) y Kshu (id 2). **Sin contraseña ni sesión**: cualquiera con la URL mira y edita los dos perfiles (elegido por Jaz: «completamente abierto»). Se quitaron login, invitaciones, `/editar`, `/invitacion` y el tope de 5.
- `utils/auth.ts`: `viewUser` (?u=slug → cookie `mtg_ver` → primera persona); `currentUser`/`requireAdmin`/`requireOwner` devuelven el perfil mirado; `requireDeckOwner` solo exige que el mazo exista. `/api/me` siempre `admin: true`.
- **Colección compartida**: constante `COL = 1` (utils/auth.ts). Inventario, compras (`wishlist`), `card_prefs`, `collection_log` y lotes se leen/escriben siempre con `user_id = 1`; los mazos de ambos perfiles cuentan en Colección (en mazos, repetidas), Compras y fichas. Los mazos siguen siendo de cada perfil. En el job: `build_engine` lee inventario y «no me gusta» de la persona 1; `compras.py` fuerza `jaz`; `mazo_editar.py` ajusta inventario de la persona 1.
- Los comandos del job siguen aceptando `--usuario` para decidir de quién es un mazo nuevo (precon-nuevo).
- Ingris (19-12): Jaz rechazó cambiar criaturas con infectar por robo/utilidad: en Ingris nunca proponer sacar una criatura con infectar. Pedidos de análisis completos se hacen por el chat (no hay botón). Revisiones pueden quitar puntos pendientes con `remove_items` en un archivo `extends`.

## Formato de mazo (21-12-2026)
- Migración 0031: `decks.format` = `commander` (por defecto, 100 cartas) o `standard` (60 cartas, sin comandante; p. ej. kits de inicio Final Fantasy ids 15 y 16). La carta insignia se guarda como «comandante» solo para cabeza y arte.
- Web: tamaño objetivo 60 (`size` en `/api/decks` y `/api/decks/[id]`; «faltan N» y Compras usan ese tamaño), sin Bracket (se muestra «Standard») y nota en la ficha. Job: `load_decks` solo analiza mazos `commander`.
- Cargar un mazo desde lista: workflow «Cargar mazo desde lista» (`mazo-nuevo.yml`, `python -m mtgjob mazo-nuevo`, listas en `listas/`, primera línea = insignia; queda `standard`).

## Precios CK (21-12-2026)
- Regla (pedido de Jaz: precio siempre de Card Kingdom y sin inflar por variantes caras): `sources/prices.py` toma la impresión **más barata con stock entre todas, foil o no**; por impresión usa NM si hay stock, si no EX. Caso Cloud/Sephiroth: la única no foil es Extended Art (US$27,99 / 11,99) y la foil del Starter Kit cuesta ~US$1,6 / 0,8. Cartas que CK no tiene siguen con respaldo de Scryfall (`source = scryfall`).
- 22-12-2026: el cron de `pedidos.yml` (cada 5 min) GitHub lo corre con horas de atraso; `mazo.yml` ahora lanza `pedidos.yml` al terminar. Si «Análisis pedido…» queda pegado, correr `gh workflow run pedidos.yml`.

- Antes de proponer sacar una carta, leer su texto completo contra la estrategia del mazo (ej.: en Sidisi, que muele su propio mazo, Crucible of Worlds, Necrotic Hex y Mister Fantastic son sinergia, no relleno). Las cartas sin datos de EDHREC (sets nuevos) también se revisan.
