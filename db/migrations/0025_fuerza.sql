-- Fuerza y resistencia (las usa el plan: remates grandes, criaturas que pegan). El job las completa desde Scryfall.
ALTER TABLE cards ADD COLUMN power TEXT;
ALTER TABLE cards ADD COLUMN toughness TEXT;
