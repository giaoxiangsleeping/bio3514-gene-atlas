-- Failure records are separate from rolled-back import batches.
BEGIN;
CREATE TABLE import_failure (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  snapshot_name text NOT NULL CHECK (btrim(snapshot_name) <> ''),
  sha256 char(64) CHECK (sha256 IS NULL OR sha256 ~ '^[0-9a-f]{64}$'),
  error_type text NOT NULL CHECK (btrim(error_type) <> ''),
  reason text NOT NULL CHECK (btrim(reason) <> ''),
  occurred_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX import_failure_time_idx ON import_failure(occurred_at DESC,id DESC);
COMMIT;
