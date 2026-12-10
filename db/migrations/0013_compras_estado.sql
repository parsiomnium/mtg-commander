-- Estado de cada carta en la lista de compras: por comprar → comprada → en camino → llegó.
ALTER TABLE wishlist ADD COLUMN status TEXT NOT NULL DEFAULT 'pendiente';
ALTER TABLE wishlist ADD COLUMN status_at TEXT;
