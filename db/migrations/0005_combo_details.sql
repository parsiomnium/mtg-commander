-- Cómo funciona cada combo (Commander Spellbook): pasos, requisitos, maná y dónde debe estar cada carta.
ALTER TABLE combos ADD COLUMN description TEXT NOT NULL DEFAULT '';
ALTER TABLE combos ADD COLUMN prereq TEXT NOT NULL DEFAULT '';       -- requisitos (fáciles + notables), uno por línea
ALTER TABLE combos ADD COLUMN mana_needed TEXT NOT NULL DEFAULT '';
ALTER TABLE combos ADD COLUMN uses TEXT NOT NULL DEFAULT '[]';       -- JSON: [{name, zones}]
ALTER TABLE combos ADD COLUMN requires TEXT NOT NULL DEFAULT '[]';   -- JSON: piezas genéricas («una criatura con…»)
ALTER TABLE combos ADD COLUMN popularity INTEGER;
