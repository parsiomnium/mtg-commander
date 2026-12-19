-- Revisión de Claude por área: cada punto dice qué arregla (una función, «mana» o «tierras»),
-- para mostrarlo también en Funciones y en Base de maná. `review_files`: archivos que amplían una revisión.
ALTER TABLE review_items ADD COLUMN area TEXT;
CREATE TABLE review_files (source_key TEXT PRIMARY KEY, created_at TEXT NOT NULL);
