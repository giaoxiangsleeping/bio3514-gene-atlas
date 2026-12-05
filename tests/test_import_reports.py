"""Import-report API integration tests against a disposable database."""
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
    cur.execute('GRANT SELECT (id,name,url) ON source TO bio3514_reader')
    cur.execute('GRANT SELECT (id,source_id,retrieved_at,release,sha256,status,input_count,inserted_count,duplicate_count,rejected_count,updated_count,mapping_audit_status,candidates_returned,candidates_examined,candidates_unexamined,mapping_query) ON import_batch TO bio3514_reader')
    cur.execute('GRANT SELECT (id,batch_id,source_identifier,reason) ON import_rejection TO bio3514_reader')
    cur.execute('GRANT SELECT (id,batch_id,accession,reason,details) ON import_unmapped TO bio3514_reader')
client=app.test_client()
r=client.get('/api/v1/import-batches'); assert r.status_code==200 and r.json['total']==0 and r.json['items']==[]
with psycopg.connect(**config) as conn,conn.cursor() as cur:
    cur.execute("INSERT INTO source(name,url) VALUES ('UniProt','https://www.uniprot.org/'),('QuickGO','https://www.ebi.ac.uk/QuickGO/')")
    cur.execute("""INSERT INTO import_batch(source_id,retrieved_at,release,sha256,status,input_count,inserted_count,rejected_count)
      VALUES (1,'2024-01-01','2024_01',repeat('a',64),'completed',3,3,0),
             (2,'2025-01-01',NULL,repeat('b',64),'completed',4,3,1)""")
    cur.execute("INSERT INTO import_rejection(batch_id,source_identifier,reason) VALUES (2,'bad-id','invalid mapping'),(2,NULL,'missing ID')")
r=client.get('/api/v1/import-batches?page_size=1'); assert r.status_code==200 and r.json['total']==2
assert r.json['items'][0]['source_name']=='QuickGO' and r.json['items'][0]['release'] is None
r=client.get('/api/v1/import-batches?page=2&page_size=1'); assert r.json['items'][0]['source_name']=='UniProt' and r.json['items'][0]['release']=='2024_01'
r=client.get('/api/v1/import-batches/2?page_size=1'); assert r.status_code==200 and r.json['batch']['source_url']=='https://www.ebi.ac.uk/QuickGO/'
assert r.json['rejections']['total']==2 and r.json['rejections']['items'][0]['source_identifier']=='bad-id' and r.json['unmapped']['status']=='not_recorded' and r.json['unmapped']['total'] is None
r=client.get('/api/v1/import-batches/2?page=2&page_size=1'); assert r.json['rejections']['items'][0]['reason']=='missing ID'
assert client.get('/api/v1/import-batches/99999').status_code==404
assert client.get('/api/v1/import-batches?page_size=101').status_code==400
assert client.get('/api/v1/import-batches/2?page=0').status_code==400
try:
    from app import connect
    with connect() as conn,conn.cursor() as cur: cur.execute('DELETE FROM import_batch')
except psycopg.errors.InsufficientPrivilege: pass
else: raise AssertionError('Reader must not modify import records')
print('Import-report checks passed: empty, provenance, pagination, missing data, errors, and read-only privilege.')
