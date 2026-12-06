-- Rangos por estrategia, partidas, sal, cartas nuevas y precio base de la lista de compras.
ALTER TABLE edhrec_themes ADD COLUMN role_avgs TEXT;          -- JSON: función -> cantidad en el mazo promedio de la estrategia

ALTER TABLE edhrec_cards ADD COLUMN is_new INTEGER NOT NULL DEFAULT 0;        -- en la lista «New Cards» de EDHREC
ALTER TABLE edhrec_theme_cards ADD COLUMN is_new INTEGER NOT NULL DEFAULT 0;

CREATE TABLE card_salt (
  card_name  TEXT PRIMARY KEY,
  salt       REAL NOT NULL,                  -- votación anual de EDHREC (0 a ~3)
  updated_at TEXT NOT NULL
);

CREATE TABLE games (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  deck_id    INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
  played_on  TEXT NOT NULL,                  -- AAAA-MM-DD
  players    INTEGER NOT NULL,
  place      INTEGER,                        -- 1 = ganó
  turn       INTEGER,                        -- turno en que terminó (opcional)
  how        TEXT,                           -- cómo ganó (opcional)
  note       TEXT,
  cards      TEXT NOT NULL DEFAULT '[]',     -- JSON: cartas destacadas
  created_at TEXT NOT NULL
);
CREATE INDEX games_deck ON games(deck_id);

ALTER TABLE wishlist ADD COLUMN base_usd REAL;   -- precio cuando se agregó (para avisar si baja)
