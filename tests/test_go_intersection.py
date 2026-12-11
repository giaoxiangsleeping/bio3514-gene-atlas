"""Validate dual-GO matching, snapshots and pagination in a disposable database."""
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
 cur.execute("INSERT INTO species VALUES (9606,'Homo sapiens')")
 cur.execute("INSERT INTO gene(namespace,external_id,species_id,symbol) VALUES ('NCBI Gene','1',9606,'A'),('NCBI Gene','2',9606,'B'),('NCBI Gene','3',9606,'C'),('NCBI Gene','4',9606,'D'),('NCBI Gene','5',9606,'E')")
 cur.execute("INSERT INTO gene_alias(gene_id,alias) VALUES (1,'SHARED'),(2,'SHARED')")
 cur.execute("INSERT INTO protein VALUES ('P1',9606,'one'),('P2',9606,'two'),('P3',9606,'three'),('P4',9606,'four')")
 cur.execute("INSERT INTO source(name,url) VALUES ('UniProt','https://example.org'),('QuickGO','https://example.org')")
 cur.execute("""INSERT INTO import_batch(source_id,retrieved_at,sha256,status) VALUES
  (1,'2024-01-01',repeat('a',64),'completed'),(2,'2024-01-01',repeat('a',64),'completed'),
  (1,'2025-01-01',repeat('b',64),'completed'),(2,'2025-01-01',repeat('b',64),'completed')""")
 cur.execute("INSERT INTO gene_protein VALUES (1,'P1',1),(2,'P2',1),(3,'P3',1),(4,'P4',1),(5,'P4',1),(1,'P1',3),(2,'P2',3)")
 cur.execute("INSERT INTO go_term VALUES ('GO:0000001'),('GO:0000002')")
 cur.execute("INSERT INTO go_term_version VALUES ('GO:0000001','v1','one','molecular_function'),('GO:0000002','v1','two','biological_process')")
 rows=[('P1','GO:0000001',2,'1',False),('P1','GO:0000001',2,'2',False),('P1','GO:0000002',2,'3',False),('P2','GO:0000001',2,'4',False),('P2','GO:0000002',2,'5',True),('P3','GO:0000002',2,'6',False),('P4','GO:0000001',2,'7',False),('P4','GO:0000002',2,'8',False),('P1','GO:0000001',4,'9',False),('P2','GO:0000001',4,'10',False),('P2','GO:0000002',4,'11',False),('P3','GO:0000001',4,'12',False),('P3','GO:0000002',4,'13',False)]
 for protein,term,batch,eid,neg in rows:
  cur.execute("""INSERT INTO annotation(protein_accession,go_id,ontology_version,batch_id,external_id,qualifier,is_not,evidence_code,reference,assigned_by)
                 VALUES (%s,%s,'v1',%s,%s,'test',%s,'IEA','ref','fixture')""",(protein,term,batch,eid,neg))
client=app.test_client(); query='go_all=GO:0000001,GO:0000002'
ambiguous=client.get('/api/v1/genes?q=SHARED&snapshot=2')
assert ambiguous.status_code==200 and ambiguous.json['total']==2
assert {x['symbol'] for x in ambiguous.json['items']}=={'A','B'}
r=client.get(f'/api/v1/proteins?{query}&snapshot=2&page_size=1');assert r.status_code==200,r.json
assert r.json['total']==2 and r.json['items'][0]['accession']=='P1' and len(r.json['items'][0]['genes'])==1
r=client.get(f'/api/v1/proteins?{query}&snapshot=2&page_size=1&page=2');assert r.json['items'][0]['accession']=='P4' and len(r.json['items'][0]['genes'])==2
r=client.get(f'/api/v1/proteins?{query}');assert r.json['total']==1 and r.json['items'][0]['accession']=='P2'
assert client.get('/api/v1/proteins?go_all=GO:0000001,GO:0000001').status_code==400
assert client.get('/api/v1/proteins?go_all=GO:0000001').status_code==400
assert client.get('/api/v1/proteins?go_all=foo,GO:0000001').status_code==400
assert client.get(f'/api/v1/proteins?{query}&snapshot=999').status_code==404
assert client.get(f'/api/v1/proteins?{query}&species=0').status_code==400
assert client.get(f'/api/v1/proteins?{query}&species=10090').json['total']==0
assert client.get(f'/api/v1/proteins?{query}&page_size=101').status_code==400
print('GO intersection checks passed: evidence, NOT, snapshot isolation, mapping, pagination and invalid inputs.')
