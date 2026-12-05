-- BIO3514 logical schema v1. Apply once to an empty PostgreSQL database.
BEGIN;
CREATE TABLE species (
  taxon_id integer PRIMARY KEY CHECK (taxon_id > 0),
  scientific_name text NOT NULL CHECK (btrim(scientific_name) <> '')
);
CREATE TABLE gene (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  namespace text NOT NULL CHECK (btrim(namespace) <> ''),
  external_id text NOT NULL CHECK (btrim(external_id) <> ''),
  species_id integer NOT NULL REFERENCES species(taxon_id) ON DELETE RESTRICT,
  symbol text,
  UNIQUE (namespace, external_id)
);
CREATE TABLE gene_alias (
  gene_id bigint NOT NULL REFERENCES gene(id) ON DELETE CASCADE,
  alias text NOT NULL CHECK (btrim(alias) <> ''),
  PRIMARY KEY (gene_id, alias)
);
CREATE TABLE protein (
  accession text PRIMARY KEY CHECK (btrim(accession) <> ''),
  species_id integer NOT NULL REFERENCES species(taxon_id) ON DELETE RESTRICT,
  name text
);
CREATE TABLE source (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name text NOT NULL UNIQUE CHECK (btrim(name) <> ''),
  url text NOT NULL CHECK (btrim(url) <> '')
);
CREATE TABLE import_batch (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  source_id bigint NOT NULL REFERENCES source(id) ON DELETE RESTRICT,
  retrieved_at timestamptz NOT NULL,
  release text,
  sha256 char(64) NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
  status text NOT NULL CHECK (status IN ('running','completed','failed')),
  input_count integer NOT NULL DEFAULT 0 CHECK (input_count >= 0),
  inserted_count integer NOT NULL DEFAULT 0 CHECK (inserted_count >= 0),
  duplicate_count integer NOT NULL DEFAULT 0 CHECK (duplicate_count >= 0),
  rejected_count integer NOT NULL DEFAULT 0 CHECK (rejected_count >= 0),
  updated_count integer NOT NULL DEFAULT 0 CHECK (updated_count >= 0),
  UNIQUE (source_id, sha256)
);
CREATE TABLE gene_protein (
  gene_id bigint NOT NULL REFERENCES gene(id) ON DELETE RESTRICT,
  protein_accession text NOT NULL REFERENCES protein(accession) ON DELETE RESTRICT,
  batch_id bigint NOT NULL REFERENCES import_batch(id) ON DELETE RESTRICT,
  PRIMARY KEY (gene_id, protein_accession, batch_id)
);
CREATE TABLE go_term (
  go_id text PRIMARY KEY CHECK (go_id ~ '^GO:[0-9]{7}$')
);
CREATE TABLE go_term_version (
  go_id text NOT NULL REFERENCES go_term(go_id) ON DELETE RESTRICT,
  ontology_version text NOT NULL CHECK (btrim(ontology_version) <> ''),
  name text NOT NULL CHECK (btrim(name) <> ''),
  aspect text NOT NULL CHECK (aspect IN ('biological_process','molecular_function','cellular_component')),
  PRIMARY KEY (go_id, ontology_version)
);
CREATE TABLE annotation (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  protein_accession text NOT NULL REFERENCES protein(accession) ON DELETE RESTRICT,
  go_id text NOT NULL,
  ontology_version text NOT NULL,
  batch_id bigint NOT NULL REFERENCES import_batch(id) ON DELETE RESTRICT,
  external_id text NOT NULL CHECK (btrim(external_id) <> ''),
  qualifier text NOT NULL CHECK (btrim(qualifier) <> ''),
  is_not boolean NOT NULL,
  evidence_code text NOT NULL CHECK (btrim(evidence_code) <> ''),
  reference text NOT NULL CHECK (btrim(reference) <> ''),
  assigned_by text NOT NULL CHECK (btrim(assigned_by) <> ''),
  annotation_date date,
  FOREIGN KEY (go_id, ontology_version) REFERENCES go_term_version(go_id, ontology_version) ON DELETE RESTRICT,
  UNIQUE (batch_id, external_id)
);
CREATE TABLE app_user (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  username text NOT NULL UNIQUE CHECK (btrim(username) <> ''),
  password_hash text NOT NULL CHECK (btrim(password_hash) <> ''),
  role text NOT NULL CHECK (role IN ('reader','maintainer'))
);
CREATE TABLE gene_set (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  owner_id bigint NOT NULL REFERENCES app_user(id) ON DELETE RESTRICT,
  name text NOT NULL CHECK (btrim(name) <> ''),
  version integer NOT NULL DEFAULT 1 CHECK (version > 0),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (owner_id, name)
);
CREATE TABLE gene_set_member (
  set_id bigint NOT NULL REFERENCES gene_set(id) ON DELETE CASCADE,
  gene_id bigint NOT NULL REFERENCES gene(id) ON DELETE RESTRICT,
  added_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (set_id, gene_id)
);
CREATE TABLE import_rejection (
  id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  batch_id bigint NOT NULL REFERENCES import_batch(id) ON DELETE RESTRICT,
  source_identifier text,
  reason text NOT NULL CHECK (btrim(reason) <> '')
);
CREATE INDEX gene_symbol_idx ON gene (lower(symbol));
CREATE INDEX gene_alias_lower_idx ON gene_alias (lower(alias));
CREATE INDEX gene_protein_protein_idx ON gene_protein (protein_accession);
CREATE INDEX annotation_go_positive_idx ON annotation (go_id, protein_accession) WHERE NOT is_not;
CREATE INDEX annotation_protein_idx ON annotation (protein_accession);
CREATE INDEX gene_set_member_gene_idx ON gene_set_member (gene_id);
COMMIT;
