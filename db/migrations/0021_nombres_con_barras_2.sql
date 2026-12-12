-- Igual que 0020, para la variante con dos espacios («SP //  // dr»).
UPDATE OR IGNORE deck_cards SET name = REPLACE(REPLACE(name, ' //  // ', '//'), ' // // ', '//') WHERE name LIKE '%//%//%';
DELETE FROM deck_cards WHERE name LIKE '%//%//%';
