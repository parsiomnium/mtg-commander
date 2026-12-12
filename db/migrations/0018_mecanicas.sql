-- Mecánicas clave de cada mazo (infectar, proliferar…) y cartas que existen para cada una (Scryfall),
-- por identidad de color. La web cruza con la colección para mostrar qué se tiene y qué comprar.
CREATE TABLE IF NOT EXISTS deck_mechanics (
  deck_id  INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
  mechanic TEXT NOT NULL,
  PRIMARY KEY (deck_id, mechanic)
);
CREATE TABLE IF NOT EXISTS mech_cards (
  mechanic    TEXT NOT NULL,
  identity    TEXT NOT NULL,                   -- colores del mazo en orden WUBRG ('' = incoloro)
  card_name   TEXT NOT NULL,
  oracle_id   TEXT,
  mana_cost   TEXT,
  type_line   TEXT,
  oracle_text TEXT,
  usd         REAL,
  rank        INTEGER,                         -- popularidad en EDHREC (menor = más jugada)
  fetched_at  TEXT NOT NULL,
  PRIMARY KEY (mechanic, identity, card_name)
);

-- Ingris pasa a infectar + proliferar + veneno (pedido por Jaz).
INSERT OR IGNORE INTO deck_mechanics (deck_id, mechanic) SELECT 9, 'infectar' WHERE EXISTS (SELECT 1 FROM decks WHERE id = 9 AND user_id = 1);
INSERT OR IGNORE INTO deck_mechanics (deck_id, mechanic) SELECT 9, 'proliferar' WHERE EXISTS (SELECT 1 FROM decks WHERE id = 9 AND user_id = 1);
INSERT OR IGNORE INTO deck_mechanics (deck_id, mechanic) SELECT 9, 'veneno' WHERE EXISTS (SELECT 1 FROM decks WHERE id = 9 AND user_id = 1);
