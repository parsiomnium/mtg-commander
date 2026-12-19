-- Revisión de Claude más compacta: motivo corto por punto y respuestas a preguntas con opciones.
ALTER TABLE review_items ADD COLUMN short TEXT;
ALTER TABLE reviews ADD COLUMN answers TEXT NOT NULL DEFAULT '{}';   -- JSON: índice de pregunta -> opción elegida
