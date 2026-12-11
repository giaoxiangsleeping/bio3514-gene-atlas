-- Preserve future set changes after the set itself is deleted. Existing changes cannot be reconstructed.
BEGIN;
CREATE TABLE gene_set_history (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  owner_id bigint NOT NULL REFERENCES app_user(id) ON DELETE RESTRICT,
  set_id bigint NOT NULL,
  action text NOT NULL CHECK (action IN ('create','rename','add_members','remove_member','delete')),
  version integer NOT NULL CHECK (version > 0),
  details jsonb NOT NULL DEFAULT '{}'::jsonb,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX gene_set_history_owner_idx ON gene_set_history(owner_id, id DESC);
COMMIT;
