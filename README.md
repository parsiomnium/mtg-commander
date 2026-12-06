# Mis mazos de Commander

Web personal para administrar mazos de Commander como una sola colección y decidir **con datos** qué carta va en qué mazo.

- **Sugerencias diarias:** qué carta conviene agregar a cada mazo, cuál sale y de dónde sacarla (copia libre, comprar o mover desde otro mazo), con todos los números a la vista.
- **Análisis por mazo:** funciones frente al promedio de EDHREC, curva de maná, fuentes de color frente a símbolos, bracket con los criterios oficiales, combos de Commander Spellbook y precio en Card Kingdom (CLP).
- **Orden:** historial de versiones con motivos, bitácora de notas, inventario de copias libres, cartas repetidas y lista de compras.

La definición completa del proyecto (principios, motor, fases) está en la ficha del proyecto.

## Cómo está armado

```
data/decks/        Listas iniciales (exportación de Moxfield)
db/migrations/     Esquema de D1 (SQLite)
job/               Job diario en Python, solo biblioteca estándar
  mtgjob/sources/  Scryfall, EDHREC, Commander Spellbook, Card Kingdom, mindicador.cl
  mtgjob/engine.py Motor de sugerencias
web/               Nuxt 4 en Cloudflare Workers + D1
  server/api/      API pública (lectura) y /api/admin (escritura, protegida)
  app/pages/       Mazos, Sugerencias, Colección, Compras, Ajustes
.github/workflows/ Pruebas, publicación y job diario
```

- La web **nunca consulta fuentes externas al mostrar una página**: lee D1. La única excepción es al pegar una lista, cuando busca en Scryfall las cartas nuevas.
- El job corre cada día a las 06:00 (Chile, horario de verano) en GitHub Actions y escribe en D1 por la API de Cloudflare.
- Lectura pública; edición solo con tu correo, por Cloudflare Access.

## Puesta en marcha (una vez)

Todo se hace desde el navegador; no necesitas instalar nada.

### 1. Cloudflare

1. Crea una cuenta gratis en [dash.cloudflare.com](https://dash.cloudflare.com).
2. **Base de datos:** Storage & Databases → D1 → *Create database* → nombre `mtg`. Copia el **Database ID**.
3. **Account ID:** aparece en la página de inicio de tu cuenta (Workers & Pages → panel derecho).
4. **API token:** My Profile → API Tokens → *Create Token* → plantilla **Edit Cloudflare Workers** → agrega el permiso de cuenta **D1: Edit** → crea el token. Copia el token. **No lo pegues en ningún chat.**

### 2. GitHub

En el repositorio: Settings → Secrets and variables → Actions.

| Tipo | Nombre | Valor |
| --- | --- | --- |
| Secret | `CLOUDFLARE_API_TOKEN` | el token del paso 1.4 |
| Secret | `CLOUDFLARE_ACCOUNT_ID` | el Account ID |
| Variable | `D1_DATABASE_ID` | el Database ID |
| Variable | `ALLOWED_EMAIL` | tu correo (el único que podrá editar) |
| Variable | `ACCESS_TEAM_DOMAIN` | se completa en el paso 4 |
| Variable | `ACCESS_AUD` | se completa en el paso 4 |

### 3. Primera publicación y carga de mazos

1. Actions → **Publicar web** → *Run workflow*. Al terminar, la web queda en `https://mtg-commander.<tu-subdominio>.workers.dev` (Workers & Pages → mtg-commander muestra la dirección).
2. Actions → **Job diario** → *Run workflow* con **seed** marcado. Carga los 5 mazos de `data/decks/` (Kwia como Principal) y descarga todos los datos. Tarda unos minutos.

### 4. Cloudflare Access (solo tú editas)

1. Zero Trust (en el menú de Cloudflare) → la primera vez elige un nombre de equipo, por ejemplo `tunombre`. Tu **team domain** es `tunombre.cloudflareaccess.com` → guárdalo en la variable `ACCESS_TEAM_DOMAIN`.
2. Access → Applications → *Add an application* → **Self-hosted**:
   - Nombre: `Mazos - edición`
   - Dominio: `mtg-commander.<tu-subdominio>.workers.dev`, ruta `editar`
   - Agrega un segundo destino con el mismo dominio y ruta `api/admin/*`
   - Política: *Allow* → Include → *Emails* → tu correo
3. Al guardar, copia el **Application Audience (AUD) Tag** → variable `ACCESS_AUD`.
4. Vuelve a correr **Publicar web** para que tome las variables.

Para editar, abre la web y toca **Entrar para editar**: Access te manda un código a tu correo.

## Uso diario

- **Actualizar un mazo:** en Moxfield, More → Export → copia el texto; en la web, el mazo → *Actualizar lista* → pega → revisa qué entra y qué sale → motivo opcional → guardar.
- **Mazo nuevo:** Mis mazos → *Agregar mazo*.
- **Sugerencias:** cada mañana aparecen las nuevas. Si no sabe si tienes otra copia libre de una carta, te lo pregunta una vez.
- **Ajustes:** pesos del motor y registro del último job.

## Desarrollo local

```bash
# Job (sin dependencias)
cd job
python -m unittest discover -s tests          # pruebas
python -m mtgjob --local dev.sqlite seed ../data/decks/*.txt --principal kwia-vigorbloom
python -m mtgjob --local dev.sqlite run       # job completo contra SQLite local (usa la red)

# Web
cd web
npm install
npm test                                      # parser y análisis
npx wrangler d1 migrations apply mtg --local
npm run preview                               # build + wrangler dev con D1 local
```

En local, sin Access configurado, la edición está permitida solo en modo desarrollo.

## Fuentes de datos

| Fuente | Qué aporta | Nota |
| --- | --- | --- |
| [Scryfall](https://scryfall.com/docs/api) | Datos de cartas, Game Changers, funciones (`otag:`) | API pública. Etiquetas configurables en `job/mtgjob/config.py` |
| [EDHREC](https://edhrec.com) | Inclusión, sinergia, mazo promedio por comandante | JSON no documentado oficialmente; si cambia, se mantiene lo último guardado |
| [Commander Spellbook](https://commanderspellbook.com) | Combos en el mazo y a una carta | API pública |
| [Card Kingdom](https://www.cardkingdom.com) | Precio de venta, impresión más barata no foil | Pricelist pública; respaldo: precio TCGplayer vía Scryfall |
| [mindicador.cl](https://mindicador.cl) | Dólar observado (Banco Central de Chile) | Diario, días hábiles |

## Fases

- [x] 1. Base de datos, carga de mazos, historial y bitácora
- [x] 2. Análisis por mazo, bracket, combos, precios, inventario y compras
- [x] 3. EDHREC y motor de sugerencias con origen de la carta
- [ ] 4. Ajuste de pesos con uso real; cargar el resto de los mazos
- [ ] 5. Colección de carpetas, links a Reddit, uso sin conexión
