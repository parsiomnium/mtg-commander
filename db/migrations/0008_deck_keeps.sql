-- «La elegí a propósito»: cartas que la persona quiere en un mazo aunque EDHREC diga poco.
-- Nunca se proponen como la carta que sale (sugerencias y recortes).
CREATE TABLE deck_keeps (
  deck_id    INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
  card_name  TEXT NOT NULL,
  reason     TEXT,
  created_at TEXT NOT NULL,
  PRIMARY KEY (deck_id, card_name)
);
