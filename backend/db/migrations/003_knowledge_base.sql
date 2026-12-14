-- Knowledge base for RAG: policy and FAQ documents, split into chunks with embeddings.
-- Unlike 002, this migration does NOT reset the table on every run, so re-seeding the shop
-- does not wipe your knowledge base. Re-index with: python rag/ingest.py
--
-- Needs the pgvector extension: use the docker image pgvector/pgvector:pg16.
-- 384 = dimensions of the embedding models used (bge-small, and the offline hash fallback).
-- If you switch to a model with another size, change vector(384) here and rebuild.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS kb_chunks (
  chunk_id SERIAL PRIMARY KEY,
  source TEXT NOT NULL,            -- file name, e.g. returns_and_refunds.md
  position INT NOT NULL,           -- order of the chunk inside the file
  heading TEXT NOT NULL,           -- e.g. "Returns and refunds > Return window"
  content TEXT NOT NULL,
  content_hash TEXT NOT NULL,      -- to skip re-embedding unchanged text
  embedder TEXT NOT NULL,          -- which embedder produced the vector
  embedding vector(384) NOT NULL,
  tsv tsvector GENERATED ALWAYS AS (to_tsvector('english', heading || ' ' || content)) STORED,
  created_at TIMESTAMPTZ DEFAULT now(),
  UNIQUE (source, position)
);

CREATE INDEX IF NOT EXISTS kb_chunks_tsv_idx ON kb_chunks USING gin (tsv);
CREATE INDEX IF NOT EXISTS kb_chunks_embedding_idx ON kb_chunks USING hnsw (embedding vector_cosine_ops);
