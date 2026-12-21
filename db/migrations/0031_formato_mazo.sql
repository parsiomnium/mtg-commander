-- Formato del mazo: 'commander' (100 cartas, comandante, bracket) o 'standard' (60 cartas, sin comandante).
-- Los kits de inicio guardan su carta insignia como «comandante» solo para tener cabeza y arte.
ALTER TABLE decks ADD COLUMN format TEXT NOT NULL DEFAULT 'commander';
UPDATE decks SET format = 'standard' WHERE name LIKE '%Starter Kit FF%';
