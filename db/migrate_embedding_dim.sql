-- Migration : passage des embeddings de 512-dim (ResNet18) à 1792-dim (EfficientNet-B4)
-- À exécuter UNE SEULE FOIS si la table product_embeddings existait déjà avec vector(512).
-- Les anciens embeddings 512-dim sont incompatibles → on vide la table et on recrée la colonne.

BEGIN;

-- 1. Supprimer l'ancien index HNSW (lié à l'ancienne dimension)
DROP INDEX IF EXISTS idx_product_embeddings_hnsw;

-- 2. Vider les anciens embeddings (incompatibles avec la nouvelle dimension)
TRUNCATE TABLE product_embeddings RESTART IDENTITY CASCADE;

-- 3. Modifier la colonne embedding vers vector(1792)
ALTER TABLE product_embeddings
    ALTER COLUMN embedding TYPE vector(1792)
    USING NULL;

-- 4. Recréer l'index HNSW pour la nouvelle dimension
CREATE INDEX idx_product_embeddings_hnsw
    ON product_embeddings USING hnsw (embedding vector_cosine_ops);

COMMIT;
