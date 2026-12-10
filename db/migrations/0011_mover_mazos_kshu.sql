-- Mazos de Jaz que pasan al perfil de Kshu (usuario 2): Lathliss (11) y Quintorius (12).
-- El slug lleva el prefijo del perfil (u2-), igual que los mazos que crea Kshu.
UPDATE decks SET user_id = 2, slug = 'u2-' || slug WHERE id IN (11, 12) AND user_id = 1 AND slug NOT LIKE 'u2-%';
-- Sugerencias pendientes que involucran esos mazos: se recalculan en el próximo análisis
UPDATE suggestions SET status = 'vencida' WHERE status IN ('nueva', 'pospuesta') AND deck_id IN (11, 12);
