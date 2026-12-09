-- Carga de la colección desde fotos: Claude lee las cartas y deja un «lote» pendiente;
-- la persona revisa lo dudoso y lo agrega. Un lote se puede deshacer completo.
CREATE TABLE import_batches (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id    INTEGER NOT NULL REFERENCES users(id),
  label      TEXT NOT NULL,                 -- «Lote 9»
  source_key TEXT NOT NULL UNIQUE,          -- archivo de origen (evita cargar dos veces)
  photos     INTEGER NOT NULL DEFAULT 0,
  status     TEXT NOT NULL DEFAULT 'pendiente' CHECK (status IN ('pendiente', 'agregado', 'deshecho', 'descartado')),
  note       TEXT,
  created_at TEXT NOT NULL,
  applied_at TEXT
);
CREATE INDEX import_batches_user ON import_batches(user_id, status);

CREATE TABLE import_items (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  batch_id   INTEGER NOT NULL REFERENCES import_batches(id) ON DELETE CASCADE,
  pos        INTEGER NOT NULL,              -- orden en las fotos
  photo      INTEGER,                       -- número de foto
  raw        TEXT,                          -- lo que se leyó en la foto
  card_name  TEXT,                          -- nombre de reglas elegido (NULL si no se leyó)
  status     TEXT NOT NULL CHECK (status IN ('ok', 'duda', 'no')),
  options    TEXT,                          -- JSON: alternativas cuando hay duda
  quantity   INTEGER NOT NULL DEFAULT 1,
  note       TEXT,
  removed    INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX import_items_batch ON import_items(batch_id, pos);

-- Historial de la colección: un lote = 1 fila; cambios a mano y salidas de mazos, 1 fila cada uno.
CREATE TABLE collection_log (
  id         INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id    INTEGER NOT NULL REFERENCES users(id),
  kind       TEXT NOT NULL CHECK (kind IN ('lote', 'deshacer', 'manual')),
  card_name  TEXT,
  delta      INTEGER NOT NULL DEFAULT 0,
  batch_id   INTEGER,
  note       TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX collection_log_user ON collection_log(user_id, id);

-- Listar copias libres sin recorrer las de otros perfiles
CREATE INDEX inventory_user_free ON inventory(user_id, free_qty);
