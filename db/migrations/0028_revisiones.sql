-- Revisiones de Claude: recomendaciones de cambios escritas por Claude (no por fórmulas).
CREATE TABLE reviews (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  deck_id     INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
  source_key  TEXT NOT NULL UNIQUE,             -- archivo revisiones/<nombre>.json
  summary     TEXT NOT NULL DEFAULT '',
  questions   TEXT NOT NULL DEFAULT '[]',       -- JSON: preguntas para la dueña
  version_id  INTEGER,                          -- versión del mazo que se revisó
  created_at  TEXT NOT NULL
);
CREATE INDEX reviews_deck ON reviews(deck_id, id);

CREATE TABLE review_items (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  review_id   INTEGER NOT NULL REFERENCES reviews(id) ON DELETE CASCADE,
  pos         INTEGER NOT NULL DEFAULT 0,
  kind        TEXT NOT NULL CHECK (kind IN ('cambio', 'sale', 'entra', 'nota')),
  card_in     TEXT,
  card_out    TEXT,
  src         TEXT,                             -- de dónde sale la que entra: libre | compra | mazo:<id> | basica
  reason      TEXT NOT NULL DEFAULT '',
  status      TEXT NOT NULL DEFAULT 'pendiente' CHECK (status IN ('pendiente', 'aplicada', 'rechazada', 'en_compras')),
  answer      TEXT,                             -- motivo del «No» o comentario
  answered_at TEXT
);
CREATE INDEX review_items_review ON review_items(review_id);

CREATE TABLE review_requests (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  deck_id     INTEGER NOT NULL REFERENCES decks(id) ON DELETE CASCADE,
  note        TEXT,
  created_at  TEXT NOT NULL,
  done_at     TEXT
);
