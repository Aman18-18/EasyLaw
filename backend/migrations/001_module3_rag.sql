BEGIN;

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS legal_documents (
    id BIGSERIAL PRIMARY KEY,
    document_key TEXT NOT NULL,
    version_fingerprint CHAR(64) NOT NULL,
    document_type TEXT NOT NULL,
    jurisdiction TEXT NOT NULL,
    document_title TEXT NOT NULL,
    act_name TEXT,
    source_type TEXT NOT NULL CHECK (
        source_type IN ('legislation', 'rules_and_notifications')
    ),
    source_file TEXT NOT NULL,
    source_sha256 CHAR(64) NOT NULL,
    extraction_file TEXT NOT NULL,
    extraction_sha256 CHAR(64) NOT NULL,
    extraction_method TEXT NOT NULL,
    ocr_provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    page_mapping JSONB NOT NULL DEFAULT '[]'::jsonb,
    effective_date DATE,
    is_current_version BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (document_key, version_fingerprint)
);

CREATE UNIQUE INDEX IF NOT EXISTS legal_documents_one_current_version
    ON legal_documents (document_key)
    WHERE is_current_version;

CREATE TABLE IF NOT EXISTS legal_chunks (
    id BIGSERIAL PRIMARY KEY,
    document_id BIGINT NOT NULL
        REFERENCES legal_documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL CHECK (chunk_index >= 0),
    section_number TEXT,
    heading TEXT,
    chunk_text TEXT NOT NULL,
    page_map JSONB NOT NULL DEFAULT '[]'::jsonb,
    chunker_version TEXT NOT NULL,
    embedding_model_id TEXT NOT NULL,
    embedding_model_revision TEXT NOT NULL,
    embedding VECTOR(768) NOT NULL,
    search_vector TSVECTOR NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (
        document_id, chunker_version, embedding_model_id,
        embedding_model_revision, chunk_index
    )
);

CREATE INDEX IF NOT EXISTS legal_chunks_embedding_hnsw
    ON legal_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS legal_chunks_search_gin
    ON legal_chunks USING gin (search_vector);

CREATE TABLE IF NOT EXISTS template_documents (
    id BIGSERIAL PRIMARY KEY,
    document_key TEXT NOT NULL,
    version_fingerprint CHAR(64) NOT NULL,
    document_type TEXT NOT NULL,
    jurisdiction TEXT NOT NULL,
    document_title TEXT NOT NULL,
    act_name TEXT,
    source_type TEXT NOT NULL CHECK (source_type = 'template'),
    source_file TEXT NOT NULL,
    source_sha256 CHAR(64) NOT NULL,
    extraction_file TEXT NOT NULL,
    extraction_sha256 CHAR(64) NOT NULL,
    extraction_method TEXT NOT NULL,
    ocr_provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    page_mapping JSONB NOT NULL DEFAULT '[]'::jsonb,
    effective_date DATE,
    is_current_version BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (document_key, version_fingerprint)
);

CREATE UNIQUE INDEX IF NOT EXISTS template_documents_one_current_version
    ON template_documents (document_key)
    WHERE is_current_version;

CREATE TABLE IF NOT EXISTS template_chunks (
    id BIGSERIAL PRIMARY KEY,
    document_id BIGINT NOT NULL
        REFERENCES template_documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL CHECK (chunk_index >= 0),
    section_number TEXT,
    heading TEXT,
    chunk_text TEXT NOT NULL,
    page_map JSONB NOT NULL DEFAULT '[]'::jsonb,
    chunker_version TEXT NOT NULL,
    embedding_model_id TEXT NOT NULL,
    embedding_model_revision TEXT NOT NULL,
    embedding VECTOR(768) NOT NULL,
    search_vector TSVECTOR NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (
        document_id, chunker_version, embedding_model_id,
        embedding_model_revision, chunk_index
    )
);

CREATE INDEX IF NOT EXISTS template_chunks_embedding_hnsw
    ON template_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX IF NOT EXISTS template_chunks_search_gin
    ON template_chunks USING gin (search_vector);

CREATE TABLE IF NOT EXISTS module3_drafts (
    id BIGSERIAL PRIMARY KEY,
    case_id INTEGER NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
    template_document_id BIGINT NOT NULL
        REFERENCES template_documents(id) ON DELETE RESTRICT,
    document_type TEXT NOT NULL,
    title TEXT NOT NULL,
    content TEXT NOT NULL,
    citations JSONB NOT NULL DEFAULT '[]'::jsonb,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS module3_drafts_case_created
    ON module3_drafts (case_id, created_at DESC);

COMMIT;
