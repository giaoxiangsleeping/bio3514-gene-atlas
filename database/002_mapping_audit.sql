-- Preserve historical unknowns; future audited UniProt snapshots can record checked exclusions.
BEGIN;
ALTER TABLE import_batch
  ADD COLUMN mapping_audit_status text NOT NULL DEFAULT 'not_recorded' CHECK (mapping_audit_status IN ('not_recorded','complete','not_applicable')),
  ADD COLUMN candidates_returned integer CHECK (candidates_returned >= 0),
  ADD COLUMN candidates_examined integer CHECK (candidates_examined >= 0),
  ADD COLUMN candidates_unexamined integer CHECK (candidates_unexamined >= 0),
  ADD COLUMN mapping_query text,
  ADD CONSTRAINT mapping_audit_counts CHECK (
    (mapping_audit_status <> 'complete' AND candidates_returned IS NULL AND candidates_examined IS NULL AND candidates_unexamined IS NULL)
    OR (mapping_audit_status = 'complete' AND candidates_returned IS NOT NULL AND candidates_examined IS NOT NULL AND candidates_unexamined IS NOT NULL AND candidates_returned = candidates_examined + candidates_unexamined AND mapping_query IS NOT NULL)
  );
CREATE TABLE import_unmapped (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  batch_id bigint NOT NULL REFERENCES import_batch(id) ON DELETE RESTRICT,
  accession text NOT NULL CHECK (btrim(accession) <> ''),
  reason text NOT NULL CHECK (btrim(reason) <> ''),
  details jsonb NOT NULL DEFAULT '{}'::jsonb,
  UNIQUE (batch_id, accession)
);
CREATE INDEX import_unmapped_batch_idx ON import_unmapped(batch_id,id);
COMMIT;
