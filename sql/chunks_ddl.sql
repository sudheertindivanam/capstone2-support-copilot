CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS chunks (
    chunk_id VARCHAR(40) PRIMARY KEY,
    strategy VARCHAR(20) NOT NULL,
    document_id VARCHAR(20) NOT NULL REFERENCES document_registry(document_id),
    title VARCHAR(255) NOT NULL,
    policy_id VARCHAR(50),
    version VARCHAR(20),
    status VARCHAR(20) NOT NULL,
    section VARCHAR(20) NOT NULL,
    product_scope TEXT[],
    region_scope VARCHAR(100),
    document_type VARCHAR(100),
    text TEXT NOT NULL,
    embedding_nomic vector(768),
    embedding_qwen vector(2560),
    text_search tsvector GENERATED ALWAYS AS (to_tsvector('english', text)) STORED
);

CREATE INDEX IF NOT EXISTS chunks_text_search_idx ON chunks USING GIN (text_search);
