-- Esquema inicial. D1 es SQLite: este archivo también se usa en los tests locales.

-- Datos de cartas (los escribe el job o la web al importar una lista).
CREATE TABLE cards (
  oracle_id        TEXT PRIMARY KEY,
  name             TEXT NOT NULL UNIQUE,
  mana_cost        TEXT,
  cmc              REAL NOT NULL DEFAULT 0,
  type_line        TEXT NOT NULL DEFAULT '',
  color_identity   TEXT NOT NULL DEFAULT '',   -- letras WUBRG ordenadas, p. ej. 'GW'
  produced_mana    TEXT NOT NULL DEFAULT '',   -- letras de maná que produce, p. ej. 'BG'
  is_land          INTEGER NOT NULL DEFAULT 0,
  game_changer     INTEGER NOT NULL DEFAULT 0,
  legal_commander  INTEGER NOT NULL DEFAULT 1,
  roles            TEXT NOT NULL DEFAULT '[]', -- JSON, desde etiquetas de Scryfall
  roles_override   TEXT,                       -- JSON, corrección manual (gana sobre roles)
  image_url        TEXT,
  scryfall_uri     TEXT,
  updated_at       TEXT NOT NULL
);

-- Nombres alternativos (cara frontal, "A/B" de Moxfield) -> carta.
CREATE TABLE card_names (
  name      TEXT PRIMARY KEY,
  oracle_id TEXT NOT NULL
);

CREATE TABLE prices (
  card_name  TEXT PRIMARY KEY,
  usd        REAL NOT NULL,
  source     TEXT NOT NULL,                    -- 'cardkingdom' o 'scryfall' (respaldo)
  updated_at TEXT NOT NULL
);

CREATE TABLE fx_rates (
  date        TEXT PRIMARY KEY,                -- YYYY-MM-DD
  clp_per_usd REAL NOT NULL
);

-- Mazos e historial.
CREATE TABLE decks (
  id                 INTEGER PRIMARY KEY AUTOINCREMENT,
  slug               TEXT NOT NULL UNIQUE,
  name               TEXT NOT NULL,
  commanders         TEXT NOT NULL DEFAULT '[]', -- JSON con nombres
  color_identity     TEXT NOT NULL DEFAULT '',
  tier               TEXT NOT NULL DEFAULT 'secundario' CHECK (tier IN ('principal', 'secundario')),
  bracket_override   INTEGER,
  current_version_id INTEGER,
  created_at         TEXT NOT NULL,
  updated_at         TEXT NOT NULL
);

CREATE TABLE deck_versions (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  deck_id    INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
  raw_text   TEXT NOT NULL,                    -- lo pegado, tal cual
  note       TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE deck_cards (
  version_id INTEGER NOT NULL REFERENCES deck_versions(id) ON DELETE CASCADE,
  name       TEXT NOT NULL,
  oracle_id  TEXT,
  quantity   INTEGER NOT NULL,
  section    TEXT NOT NULL CHECK (section IN ('main', 'commander')),
  PRIMARY KEY (version_id, name, section)
);

CREATE TABLE changes (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  deck_id    INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
  version_id INTEGER NOT NULL REFERENCES deck_versions(id) ON DELETE CASCADE,
  card_name  TEXT NOT NULL,
  direction  TEXT NOT NULL CHECK (direction IN ('in', 'out')),
  quantity   INTEGER NOT NULL,
  reason     TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX changes_card ON changes(card_name);

CREATE TABLE journal (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  deck_id    INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
  body       TEXT NOT NULL,
  cards      TEXT NOT NULL DEFAULT '[]',        -- JSON: cartas del mazo nombradas en la nota
  created_at TEXT NOT NULL
);

-- Copias libres (fuera de los mazos).
CREATE TABLE inventory (
  card_name  TEXT PRIMARY KEY,
  free_qty   INTEGER NOT NULL DEFAULT 0,       -- 0 con known=1 significa "no tengo"
  known      INTEGER NOT NULL DEFAULT 1,
  source     TEXT NOT NULL CHECK (source IN ('respuesta', 'salida', 'importacion')),
  updated_at TEXT NOT NULL
);

-- Lista de compras (cartas que quiero comprar).
CREATE TABLE wishlist (
  card_name  TEXT PRIMARY KEY,
  deck_id    INTEGER REFERENCES decks(id) ON DELETE SET NULL,
  note       TEXT,
  created_at TEXT NOT NULL
);

-- Datos externos por comandante y por mazo (los escribe el job).
CREATE TABLE edhrec_commander (
  slug        TEXT PRIMARY KEY,
  num_decks   INTEGER NOT NULL DEFAULT 0,
  role_avgs   TEXT NOT NULL DEFAULT '{}',      -- JSON: función -> cantidad en el mazo promedio
  fetched_at  TEXT NOT NULL
);

CREATE TABLE edhrec_cards (
  slug            TEXT NOT NULL,
  card_name       TEXT NOT NULL,
  inclusion       REAL NOT NULL,               -- % de mazos del comandante que la juegan
  synergy         REAL NOT NULL,               -- puntos porcentuales
  num_decks       INTEGER NOT NULL DEFAULT 0,
  potential_decks INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (slug, card_name)
);

CREATE TABLE combos (
  deck_id    INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
  combo_id   TEXT NOT NULL,
  kind       TEXT NOT NULL CHECK (kind IN ('incluido', 'casi')),
  cards      TEXT NOT NULL,                    -- JSON
  missing    TEXT NOT NULL DEFAULT '[]',       -- JSON: cartas que faltan (solo 'casi')
  produces   TEXT NOT NULL DEFAULT '',
  PRIMARY KEY (deck_id, combo_id)
);

CREATE TABLE bracket (
  deck_id     INTEGER PRIMARY KEY REFERENCES decks(id) ON DELETE CASCADE,
  computed    INTEGER NOT NULL,
  criteria    TEXT NOT NULL,                   -- JSON con cada criterio y sus cartas
  computed_at TEXT NOT NULL
);

CREATE TABLE suggestions (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  card_name   TEXT NOT NULL,
  deck_id     INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
  out_name    TEXT NOT NULL DEFAULT '',        -- '' = llena un hueco
  gain        REAL NOT NULL,
  detail      TEXT NOT NULL,                   -- JSON con todos los términos y las opciones de origen
  fingerprint TEXT NOT NULL,
  status      TEXT NOT NULL DEFAULT 'nueva' CHECK (status IN ('nueva', 'aplicada', 'descartada', 'pospuesta', 'vencida')),
  status_reason TEXT,
  snooze_until  TEXT,
  created_at  TEXT NOT NULL,
  updated_at  TEXT NOT NULL,
  UNIQUE (card_name, deck_id, out_name)
);

CREATE TABLE settings (
  key   TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
INSERT INTO settings (key, value) VALUES
  ('weight_inclusion', '0.5'),
  ('weight_synergy', '0.5'),
  ('weight_deficit', '20'),
  ('tier_weight_principal', '3'),
  ('tier_weight_secundario', '1'),
  ('min_gain', '5');

CREATE TABLE job_runs (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  started_at  TEXT NOT NULL,
  finished_at TEXT,
  ok          INTEGER,
  log         TEXT
);
