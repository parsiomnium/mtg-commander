-- Estrategias (temas de EDHREC) por comandante, las que elige la usuaria por mazo, y sus preferencias de cartas.
CREATE TABLE edhrec_themes (
  slug        TEXT NOT NULL,                  -- comandante
  theme       TEXT NOT NULL,                  -- slug del tema en EDHREC (infect, tokens…)
  name        TEXT NOT NULL,
  num_decks   INTEGER NOT NULL DEFAULT 0,
  fetched_at  TEXT,                           -- cuándo se bajaron sus cartas (NULL = solo listado)
  PRIMARY KEY (slug, theme)
);

CREATE TABLE edhrec_theme_cards (
  slug            TEXT NOT NULL,
  theme           TEXT NOT NULL,
  card_name       TEXT NOT NULL,
  inclusion       REAL NOT NULL,
  synergy         REAL NOT NULL,
  num_decks       INTEGER,
  potential_decks INTEGER,
  PRIMARY KEY (slug, theme, card_name)
);

CREATE TABLE deck_themes (
  deck_id  INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
  theme    TEXT NOT NULL,
  PRIMARY KEY (deck_id, theme)
);

ALTER TABLE decks ADD COLUMN strategy_note TEXT;

-- Cartas que no le gustan: no se sugieren en ningún mazo (se puede deshacer).
CREATE TABLE card_prefs (
  card_name   TEXT PRIMARY KEY,
  pref        TEXT NOT NULL DEFAULT 'no_me_gusta',
  reason      TEXT,
  created_at  TEXT NOT NULL
);
