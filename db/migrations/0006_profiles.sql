-- Perfiles: hasta 5 personas. Todo es público; cada una edita solo lo suyo.
-- Los datos de cartas, precios, EDHREC y combos son compartidos.
CREATE TABLE users (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  slug         TEXT NOT NULL UNIQUE,            -- para enlaces (?u=jaz)
  name         TEXT NOT NULL,
  pass_salt    TEXT,
  pass_hash    TEXT,
  invite_token TEXT UNIQUE,                     -- mientras no haya creado su clave
  is_admin     INTEGER NOT NULL DEFAULT 0,      -- invita personas y cambia ajustes globales
  created_at   TEXT NOT NULL
);
-- La dueña actual: conserva su clave de edición.
INSERT INTO users (id, slug, name, pass_salt, pass_hash, is_admin, created_at)
VALUES (1, 'jaz', 'Jaz',
        (SELECT value FROM settings WHERE key = 'edit_salt'),
        (SELECT value FROM settings WHERE key = 'edit_hash'),
        1, strftime('%Y-%m-%dT%H:%M:%SZ', 'now'));

ALTER TABLE decks ADD COLUMN user_id INTEGER NOT NULL DEFAULT 1;  -- users(id); sin REFERENCES: SQLite no lo permite en ALTER con valor por defecto
CREATE INDEX decks_user ON decks(user_id);

-- Tablas con clave por carta: pasan a clave (persona, carta). No tienen tablas hijas.
CREATE TABLE inventory_new (
  user_id    INTEGER NOT NULL DEFAULT 1 REFERENCES users(id),
  card_name  TEXT NOT NULL,
  free_qty   INTEGER NOT NULL DEFAULT 0,
  known      INTEGER NOT NULL DEFAULT 1,
  source     TEXT NOT NULL CHECK (source IN ('respuesta', 'salida', 'importacion')),
  updated_at TEXT NOT NULL,
  PRIMARY KEY (user_id, card_name)
);
INSERT INTO inventory_new (user_id, card_name, free_qty, known, source, updated_at)
  SELECT 1, card_name, free_qty, known, source, updated_at FROM inventory;
DROP TABLE inventory;
ALTER TABLE inventory_new RENAME TO inventory;

CREATE TABLE wishlist_new (
  user_id    INTEGER NOT NULL DEFAULT 1 REFERENCES users(id),
  card_name  TEXT NOT NULL,
  deck_id    INTEGER REFERENCES decks(id) ON DELETE SET NULL,
  note       TEXT,
  created_at TEXT NOT NULL,
  base_usd   REAL,
  PRIMARY KEY (user_id, card_name)
);
INSERT INTO wishlist_new (user_id, card_name, deck_id, note, created_at, base_usd)
  SELECT 1, card_name, deck_id, note, created_at, base_usd FROM wishlist;
DROP TABLE wishlist;
ALTER TABLE wishlist_new RENAME TO wishlist;

CREATE TABLE card_prefs_new (
  user_id     INTEGER NOT NULL DEFAULT 1 REFERENCES users(id),
  card_name   TEXT NOT NULL,
  pref        TEXT NOT NULL DEFAULT 'no_me_gusta',
  reason      TEXT,
  created_at  TEXT NOT NULL,
  PRIMARY KEY (user_id, card_name)
);
INSERT INTO card_prefs_new (user_id, card_name, pref, reason, created_at)
  SELECT 1, card_name, pref, reason, created_at FROM card_prefs;
DROP TABLE card_prefs;
ALTER TABLE card_prefs_new RENAME TO card_prefs;
