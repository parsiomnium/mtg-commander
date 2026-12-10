-- «No es mejora»: pares (entra, sale) de mejora directa que el perfil rechazó. No se vuelven a proponer y
-- los rechazos por tipo de carta (removal, tutor…) bajan el puntaje de pares parecidos.
CREATE TABLE IF NOT EXISTS direct_rejects (
  user_id    INTEGER NOT NULL,
  card_name  TEXT NOT NULL,
  out_name   TEXT NOT NULL,
  category   TEXT,
  created_at TEXT NOT NULL,
  PRIMARY KEY (user_id, card_name, out_name)
);
