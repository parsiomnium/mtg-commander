-- Objetivo por mazo: rol (prioridad, proyecto, donante, intocable), bracket meta y tope de precio por carta (US$ Card Kingdom).
ALTER TABLE decks ADD COLUMN role TEXT NOT NULL DEFAULT 'donante';
ALTER TABLE decks ADD COLUMN target_bracket INTEGER;
ALTER TABLE decks ADD COLUMN max_card_usd REAL;
UPDATE decks SET role = 'prioridad' WHERE tier = 'principal';

-- Objetivos de Jaz (dic 2026)
UPDATE decks SET role = 'prioridad', tier = 'principal', target_bracket = 3 WHERE id IN (1, 3, 9) AND user_id = 1;
UPDATE decks SET role = 'prioridad', tier = 'principal', max_card_usd = 10 WHERE id = 7 AND user_id = 1;
UPDATE decks SET role = 'proyecto', target_bracket = 4 WHERE id = 2 AND user_id = 1;
UPDATE decks SET role = 'donante' WHERE id IN (4, 5, 6, 8, 10, 13) AND user_id = 1;

-- Vista «Redistribuir»: mejor destino de cada carta disponible (la calcula el job en cada análisis).
CREATE TABLE IF NOT EXISTS redistribution (
  user_id     INTEGER NOT NULL,
  card_name   TEXT NOT NULL,
  data        TEXT NOT NULL,                   -- JSON
  net         REAL NOT NULL,
  computed_at TEXT NOT NULL,
  PRIMARY KEY (user_id, card_name)
);
