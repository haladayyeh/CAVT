-- CAVT AI Documentation Officer: shared database schema.
-- Runs automatically the first time the Postgres container starts.
-- Both services use it: the .NET API reads it, the Python ingestion writes documents + chunks.

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Arabic/English normalization used for keyword search (same function at index and query time).
-- Removes diacritics and tatweel, unifies alef forms, ya/alef maqsura, ta marbuta, Arabic-Indic digits.
CREATE OR REPLACE FUNCTION ar_normalize(t text) RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  SELECT translate(
           translate(
             regexp_replace(lower(coalesce(t, '')), '[\u064B-\u065F\u0670\u0640]', '', 'g'),
             'أإآٱىة', 'اااايه'),
           '٠١٢٣٤٥٦٧٨٩', '0123456789')
$$;

CREATE TABLE users (
  id            serial PRIMARY KEY,
  username      text NOT NULL UNIQUE,
  display_name  text NOT NULL,
  password_hash text NOT NULL,
  role          text NOT NULL,          -- admin | records_officer | procurement | hr | training | staff
  department    text
);

CREATE TABLE documents (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  source          text NOT NULL CHECK (source IN ('diwan', 'folder')),
  external_ref    text,                 -- DIWAN reference number or original file path
  title           text NOT NULL,
  lang            text,                 -- ar | en | mixed
  department      text,
  folder_path     text,
  doc_type        text,                 -- letter | procedure | minutes | agreement | report | ...
  status          text NOT NULL DEFAULT 'unknown'
                  CHECK (status IN ('approved', 'draft', 'superseded', 'unknown')),
  version_group   text,                 -- same value for all versions of one document
  version_label   text,
  supersedes_id   uuid REFERENCES documents(id),
  doc_date        date,
  classification  text NOT NULL DEFAULT 'internal'
                  CHECK (classification IN ('public', 'internal', 'restricted')),
  allowed_roles   text[] NOT NULL DEFAULT '{}',
  correspondent   text,                 -- partner / external party (DIWAN)
  direction       text CHECK (direction IN ('incoming', 'outgoing')),
  reply_status    text CHECK (reply_status IN ('pending', 'replied', 'not_required')),
  due_date        date,
  file_path       text,
  ocr_confidence  real,                 -- null = born-digital text; 0..1 for scanned
  created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE chunks (
  id             bigserial PRIMARY KEY,
  document_id    uuid NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  chunk_index    int NOT NULL,
  page           int,
  text           text NOT NULL,
  lang           text,
  ocr_confidence real,
  embedding      vector(1024),          -- BAAI/bge-m3
  tsv            tsvector GENERATED ALWAYS AS (to_tsvector('simple', ar_normalize(text))) STORED
);

-- Simulated write actions. Approving one NEVER changes documents: it only records the decision.
CREATE TABLE pending_actions (
  id            bigserial PRIMARY KEY,
  type          text NOT NULL,          -- file_document | update_metadata
  document_id   uuid REFERENCES documents(id),
  payload       jsonb NOT NULL,         -- what the agent proposed
  final_payload jsonb,                  -- what the reviewer accepted (after override)
  proposed_by   text NOT NULL,
  status        text NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'approved', 'rejected', 'overridden')),
  reviewer      text,
  review_note   text,
  created_at    timestamptz NOT NULL DEFAULT now(),
  reviewed_at   timestamptz
);

CREATE TABLE audit_log (
  id        bigserial PRIMARY KEY,
  at        timestamptz NOT NULL DEFAULT now(),
  username  text NOT NULL,
  action    text NOT NULL,
  details   jsonb
);

CREATE INDEX chunks_doc_idx       ON chunks (document_id);
CREATE INDEX chunks_tsv_idx       ON chunks USING gin (tsv);
CREATE INDEX chunks_embedding_idx ON chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX documents_roles_idx  ON documents USING gin (allowed_roles);
CREATE INDEX documents_group_idx  ON documents (version_group);
