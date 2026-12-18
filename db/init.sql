-- CAVT AI Documentation Officer: shared database schema.
-- Runs automatically the first time the Postgres container starts.
-- Both services use it: the .NET API reads it, the Python ingestion writes documents + chunks.

CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Arabic/English normalization used for keyword search (same function at index and query time).
-- Kept in step with ai-service/app/normalize.py: diacritics, tatweel, bidi marks, alef forms,
-- ya/alef maqsura, ta marbuta, hamza on waw/ya, standalone hamza, doubled waw, Arabic/Persian digits,
-- and digits glued to letters ("45دينار" -> "45 دينار").
CREATE OR REPLACE FUNCTION ar_normalize(t text) RETURNS text
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  SELECT regexp_replace(regexp_replace(regexp_replace(
           replace(replace(
             translate(
               regexp_replace(lower(coalesce(t, '')), '[\u064B-\u065F\u0670\u0640\u200E\u200F\u202A-\u202E\u2066-\u2069]', '', 'g'),
               'أإآٱىةؤئ٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', 'اااايهوي01234567890123456789'),
             'ء', ''), 'وو', 'و'),
           '([0-9])([^0-9[:space:][:punct:]])', '\1 \2', 'g'),
           '([^0-9[:space:][:punct:]])([0-9])', '\1 \2', 'g'),
         '[[:space:]]+', ' ', 'g')
$$;

CREATE TABLE users (
  id            serial PRIMARY KEY,
  username      text NOT NULL UNIQUE,
  display_name  text NOT NULL,
  password_hash text NOT NULL,
  role          text NOT NULL           -- admin | manager | employee | student
                CHECK (role IN ('admin', 'manager', 'employee', 'student')),
  department    text                    -- English department key, same values as documents.department
);

CREATE TABLE documents (
  id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  source          text NOT NULL CHECK (source IN ('diwan', 'folder', 'upload')),
  external_ref    text,                 -- DIWAN reference number or original file path
  title           text NOT NULL,
  lang            text,                 -- ar | en | mixed
  department      text,                 -- owning department (English key: Procurement, HR, Training, ...)
  folder_path     text,
  doc_type        text,                 -- letter | procedure | minutes | agreement | report | ...
  status          text NOT NULL DEFAULT 'unknown'
                  CHECK (status IN ('approved', 'draft', 'superseded', 'unknown')),
  version_group   text,                 -- same value for all versions of one document
  version_label   text,
  supersedes_id   uuid REFERENCES documents(id),
  doc_date        date,
  -- ACCESS is decided by classification_level + department + status (backend Security/AccessPolicy.cs):
  --   0 public: everyone | 1 internal: all staff, not students | 2 confidential: owning department + admin
  --   3 restricted: manager of the owning department + admin | draft: owning department + admin only
  --   NULL level or NULL department (not classified yet): admin only
  classification_level smallint CHECK (classification_level BETWEEN 0 AND 3),
  classification  text NOT NULL DEFAULT 'internal'          -- display label only, not used for access
                  CHECK (classification IN ('public', 'internal', 'restricted')),
  allowed_roles   text[] NOT NULL DEFAULT '{}',             -- legacy, not used for access
  owner           text,                 -- responsible person / role (from the classification guide)
  tags            text[] NOT NULL DEFAULT '{}',
  uploaded_by     text,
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
CREATE INDEX documents_access_idx ON documents (classification_level, department);
CREATE INDEX documents_group_idx  ON documents (version_group);
