-- Lathril: Jaz quiere Cultivate, Farseek y Beast Within ahí (tiene copias de sobra). Piezas protegidas del plan.
UPDATE decks SET plan = json_set(plan, '$.protected', json('["Cultivate","Farseek","Beast Within"]'))
WHERE id = 2 AND user_id = 1 AND plan IS NOT NULL;
