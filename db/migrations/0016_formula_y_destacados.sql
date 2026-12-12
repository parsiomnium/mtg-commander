-- Fórmula de valor: EDHREC pesa menos (popular no es lo mismo que buena en tu mazo) y la estrategia más.
INSERT INTO settings (key, value) VALUES ('weight_inclusion', '0.25') ON CONFLICT(key) DO UPDATE SET value = excluded.value;
INSERT INTO settings (key, value) VALUES ('weight_strategy', '0.6') ON CONFLICT(key) DO UPDATE SET value = excluded.value;
INSERT INTO settings (key, value) VALUES ('weight_role', '8') ON CONFLICT(key) DO UPDATE SET value = excluded.value;

-- «Destacado» (sale grande en Inicio) separado de «Principal» (peso en las sugerencias).
ALTER TABLE decks ADD COLUMN featured INTEGER NOT NULL DEFAULT 0;
UPDATE decks SET featured = 1 WHERE tier = 'principal';
-- Oloro pasa a Principal sin destacarse (pedido por Jaz).
UPDATE decks SET tier = 'principal', priority = NULL WHERE id = 3 AND user_id = 1;

-- Precons: lista oficial (MTGJSON) para comparar.
ALTER TABLE decks ADD COLUMN precon TEXT;            -- fileName de MTGJSON
CREATE TABLE IF NOT EXISTS precon_index (
  file_name    TEXT PRIMARY KEY,
  name         TEXT NOT NULL,
  code         TEXT,
  release_date TEXT
);
CREATE TABLE IF NOT EXISTS precon_lists (
  file_name  TEXT PRIMARY KEY,
  commanders TEXT NOT NULL,                          -- JSON [nombres]
  cards      TEXT NOT NULL,                          -- JSON {nombre: cantidad} sin comandantes
  fetched_at TEXT NOT NULL
);
