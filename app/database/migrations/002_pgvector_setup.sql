-- Migration 002: Vector Extension & Property Embeddings
-- Enables pgvector and creates property_embeddings table

CREATE EXTENSION IF NOT EXISTS vector;

-- 17. Property Embeddings table for semantic similarity search
CREATE TABLE IF NOT EXISTS property_embeddings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id UUID NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    embedding vector(384) NOT NULL, -- 384 dims for sentence-transformers/all-MiniLM-L6-v2 or FastEmbed
    embedded_text TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_property_embedding UNIQUE (property_id)
);
