-- Migration : ajout de la table stock_movements
-- A executer UNE SEULE FOIS sur les bases existantes.
-- Les nouvelles installations utilisent directement db/init.sql.

BEGIN;

CREATE TABLE IF NOT EXISTS stock_movements (
    id SERIAL PRIMARY KEY,
    product_id UUID REFERENCES products(id) ON DELETE CASCADE NOT NULL,
    movement_type VARCHAR(50) NOT NULL,
    quantity_change INTEGER NOT NULL,
    quantity_after INTEGER NOT NULL,
    reference_id VARCHAR(255),
    note TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_stock_movements_product
ON stock_movements (product_id, created_at DESC);

COMMIT;
