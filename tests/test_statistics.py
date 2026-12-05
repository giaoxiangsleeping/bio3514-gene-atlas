"""Statistics integration tests against an isolated disposable PostgreSQL database."""
import os,sys
from pathlib import Path
import psycopg
from psycopg import sql
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app import app

config=dict(host='127.0.0.1',port=os.environ['POSTGRES_PORT'],dbname='bio3514',user='postgres',password=os.environ['POSTGRES_PASSWORD'])
with psycopg.connect(**config) as conn,conn.cursor() as cur:
    cur.execute(sql.SQL('CREATE ROLE bio3514_reader LOGIN PASSWORD {}').format(sql.Literal(os.environ['DB_READER_PASSWORD'])))
    cur.execute('GRANT USAGE ON SCHEMA public TO bio3514_reader')
    cur.execute('GRANT SELECT ON species,gene,gene_alias,protein,gene_protein,go_term,go_term_version,annotation TO bio3514_reader')
    cur.execute('GRANT SELECT (id,name) ON source TO bio3514_reader')
    cur.execute('GRANT SELECT (id,source_id,retrieved_at,sha256,status,release) ON import_batch TO bio3514_reader')
client=app.test_client()
r=client.get('/api/v1/statistics/annotations'); assert r.status_code==200 and r.json['batch'] is None
with psycopg.connect(**config) as conn,conn.cursor() as cur:
    cur.execute("INSERT INTO species VALUES (9606,'Homo sapiens')")
    cur.execute("INSERT INTO protein VALUES ('P1',9606,'one'),('P2',9606,'two')")
    cur.execute("INSERT INTO source(name,url) VALUES ('QuickGO','https://example.org'),('UniProt','https://example.org')")
    cur.execute("INSERT INTO import_batch(source_id,retrieved_at,sha256,status) VALUES (1,'2024-01-01',repeat('a',64),'completed'),(1,'2025-01-01',repeat('b',64),'completed'),(1,'2026-01-01',repeat('c',64),'failed'),(2,'2024-01-01',repeat('a',64),'completed'),(2,'2025-01-01',repeat('b',64),'completed')")
    cur.execute("INSERT INTO go_term VALUES ('GO:0000001'),('GO:0000002')")
    cur.execute("INSERT INTO go_term_version VALUES ('GO:0000001','v1','one','molecular_function'),('GO:0000002','v1','two','biological_process')")
    cur.execute('''INSERT INTO annotation(protein_accession,go_id,ontology_version,batch_id,external_id,qualifier,is_not,evidence_code,reference,assigned_by) VALUES
        ('P1','GO:0000001','v1',2,'1','enables',false,'IEA','ref','src'),
        ('P1','GO:0000001','v1',2,'2','enables',false,'IPI','ref','src'),
        ('P2','GO:0000001','v1',2,'3','enables',false,'IEA','ref','src'),
        ('P1','GO:0000002','v1',2,'4','involved_in',false,'IDA','ref','src'),
        ('P2','GO:0000002','v1',2,'5','NOT|involved_in',true,'IDA','ref','src'),
        ('P2','GO:0000002','v1',1,'6','involved_in',false,'IEA','ref','src')''')
r=client.get('/api/v1/statistics/annotations?species=9606'); assert r.status_code==200, r.json
assert r.json['batch']['id']==2
assert r.json['totals']=={'proteins':2,'annotations':4}
aspects={x['category']:x for x in r.json['aspects']}; evidence={x['category']:x for x in r.json['evidence']}
assert aspects['molecular_function']['proteins']==2 and aspects['molecular_function']['annotations']==3
assert aspects['biological_process']['proteins']==1 and aspects['biological_process']['annotations']==1
assert evidence['IEA']['proteins']==2 and evidence['IEA']['annotations']==2
assert evidence['IPI']['proteins']==1 and evidence['IPI']['annotations']==1
assert client.get('/api/v1/statistics/annotations?species=abc').status_code==400
assert client.get('/api/v1/statistics/annotations?species=0').status_code==400
r=client.get('/api/v1/statistics/annotations?species=10090'); assert r.json['totals']=={'proteins':0,'annotations':0}
print('Statistics checks passed: evidence counts, distinct proteins, NOT, batches, empty and invalid input.')
