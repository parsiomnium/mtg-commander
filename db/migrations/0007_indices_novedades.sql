-- Novedades: antes se recorría toda edhrec_cards y edhrec_theme_cards en cada carga del inicio y de compras
-- (decenas de miles de filas leídas por visita). Con estos índices parciales solo se leen las cartas nuevas.
CREATE INDEX edhrec_cards_new ON edhrec_cards(card_name) WHERE is_new = 1;
CREATE INDEX edhrec_theme_cards_new ON edhrec_theme_cards(theme) WHERE is_new = 1;
CREATE INDEX deck_themes_theme ON deck_themes(theme);
CREATE INDEX changes_deck ON changes(deck_id);
CREATE INDEX journal_deck ON journal(deck_id);
CREATE INDEX suggestions_deck ON suggestions(deck_id, status);
