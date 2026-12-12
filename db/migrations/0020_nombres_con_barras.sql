-- Arreglo: «SP//dr, Piloted by Peni» se guardó como «SP // // dr, Piloted by Peni» (la barra doble se tomó como carta partida).
UPDATE OR IGNORE deck_cards SET name = REPLACE(name, ' // // ', '//') WHERE name LIKE '% // // %';
DELETE FROM deck_cards WHERE name LIKE '% // // %';
