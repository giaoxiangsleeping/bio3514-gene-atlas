"""Create a limited role for the gene-set service in the configured PostgreSQL database."""
import os
import psycopg
from psycopg import sql

with psycopg.connect(host=os.environ.get('DB_HOST','127.0.0.1'),port=os.environ.get('POSTGRES_PORT','55432'),dbname=os.environ.get('DB_NAME','bio3514'),user=os.environ.get('DB_ADMIN_USER','bio3514_admin'),password=os.environ['POSTGRES_PASSWORD']) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname='bio3514_sets'")
        password=sql.Literal(os.environ['DB_SETS_PASSWORD'])
        if cur.fetchone() is None: cur.execute(sql.SQL('CREATE ROLE bio3514_sets LOGIN PASSWORD {}').format(password))
        else: cur.execute(sql.SQL('ALTER ROLE bio3514_sets LOGIN PASSWORD {}').format(password))
        cur.execute('REVOKE ALL ON ALL TABLES IN SCHEMA public FROM bio3514_sets')
        cur.execute('REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM bio3514_sets')
        cur.execute('GRANT USAGE ON SCHEMA public TO bio3514_sets')
        cur.execute('GRANT SELECT ON gene, gene_set, gene_set_member TO bio3514_sets')
        cur.execute('GRANT INSERT, UPDATE, DELETE ON gene_set TO bio3514_sets')
        cur.execute('GRANT INSERT, DELETE ON gene_set_member TO bio3514_sets')
        cur.execute('GRANT USAGE, SELECT ON SEQUENCE gene_set_id_seq TO bio3514_sets')
        cur.execute('GRANT SELECT, INSERT ON gene_set_history TO bio3514_sets')
        cur.execute('GRANT SELECT ON import_failure TO bio3514_sets')
        cur.execute('GRANT USAGE, SELECT ON SEQUENCE gene_set_history_id_seq TO bio3514_sets')
print('Restricted gene-set role configured.')
