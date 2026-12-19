-- Partidas: qué faltó o sobró (para mejorar el análisis). feedback = se respondió la pregunta (aunque no faltara nada).
ALTER TABLE games ADD COLUMN lacked TEXT NOT NULL DEFAULT '[]';
ALTER TABLE games ADD COLUMN feedback INTEGER NOT NULL DEFAULT 0;
