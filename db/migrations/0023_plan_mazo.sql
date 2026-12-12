-- Plan del mazo (JSON): {"wins":[], "wants":[], "spends":[], "protects":[], "protected":[]}. NULL = sin plan guardado.
-- Lo usa el motor (job/mtgjob/plan.py) y se edita en la pestaña Estrategia.
ALTER TABLE decks ADD COLUMN plan TEXT;

-- Ingris: full infectar + proliferar (lo pidió Jaz). Gana con veneno atacando; los −1/−1 se aprovechan con proliferar.
UPDATE decks SET plan = '{"wins":["veneno"],"wants":["ataque"],"spends":["contadores_m1"],"protects":["criaturas"],"protected":[]}'
WHERE id = 9 AND user_id = 1;
