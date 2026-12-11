"""Create a project-specific read-only database role using admin credentials from environment."""
import os
import psycopg
from psycopg import sql

password = os.environ['DB_READER_PASSWORD']
with psycopg.connect(host=os.environ.get('DB_HOST','127.0.0.1'), port=os.environ.get('POSTGRES_PORT','55432'), dbname='bio3514', user='bio3514_admin', password=os.environ['POSTGRES_PASSWORD']) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname = 'bio3514_reader'")
        if cur.fetchone() is None:
            cur.execute(sql.SQL('CREATE ROLE bio3514_reader LOGIN PASSWORD {}').format(sql.Literal(password)))
        else:
            cur.execute(sql.SQL('ALTER ROLE bio3514_reader LOGIN PASSWORD {}').format(sql.Literal(password)))
        cur.execute('REVOKE ALL ON ALL TABLES IN SCHEMA public FROM bio3514_reader')
        cur.execute('GRANT USAGE ON SCHEMA public TO bio3514_reader')
        cur.execute('GRANT SELECT ON species, gene, gene_alias, protein, gene_protein, go_term, go_term_version, annotation TO bio3514_reader')
        cur.execute('GRANT SELECT (id, name, url) ON source TO bio3514_reader')
        cur.execute('GRANT SELECT (id, source_id, retrieved_at, release, sha256, status, input_count, inserted_count, duplicate_count, rejected_count, updated_count, mapping_audit_status, candidates_returned, candidates_examined, candidates_unexamined, mapping_query) ON import_batch TO bio3514_reader')
        cur.execute('GRANT SELECT (id, batch_id, source_identifier, reason) ON import_rejection TO bio3514_reader')
        cur.execute('GRANT SELECT (id, batch_id, accession, reason, details) ON import_unmapped TO bio3514_reader')
print('Read-only database role configured.')
