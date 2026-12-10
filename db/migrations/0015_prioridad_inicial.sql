-- Orden inicial pedido por Jaz: Oloro, Lathril, Scarab God, Sidisi (el resto sin orden).
UPDATE decks SET priority = 1 WHERE id = 3 AND user_id = 1;
UPDATE decks SET priority = 2 WHERE id = 2 AND user_id = 1;
UPDATE decks SET priority = 3 WHERE id = 5 AND user_id = 1;
UPDATE decks SET priority = 4 WHERE id = 4 AND user_id = 1;
