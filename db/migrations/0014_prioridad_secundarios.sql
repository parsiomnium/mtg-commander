-- Orden de prioridad de los mazos secundarios (1 = más prioridad; NULL = sin orden, va al final).
ALTER TABLE decks ADD COLUMN priority INTEGER;
