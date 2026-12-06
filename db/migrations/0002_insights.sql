-- Texto de reglas de cada carta, análisis guardados por mazo y brackets en que se juegan Kwia e Ingris.
ALTER TABLE cards ADD COLUMN oracle_text TEXT;

CREATE TABLE deck_insights (
  deck_id     INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
  kind        TEXT NOT NULL,                  -- 'cuts' (recortes a 100) | 'bracket_plan'
  data        TEXT NOT NULL,                  -- JSON
  computed_at TEXT NOT NULL,
  PRIMARY KEY (deck_id, kind)
);

UPDATE decks SET bracket_override = 3 WHERE slug IN ('kwia-vigorbloom', 'ingris-stingerquill') AND bracket_override IS NULL;
