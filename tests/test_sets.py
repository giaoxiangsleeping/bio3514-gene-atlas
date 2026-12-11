"""Gene-set integration checks; run only against an isolated disposable test database."""
import os,sys,csv,io
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from pathlib import Path
import psycopg
from psycopg import sql
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app import app

config=dict(host='127.0.0.1',port=os.environ['POSTGRES_PORT'],dbname='bio3514',user='postgres',password=os.environ['POSTGRES_PASSWORD'])
with psycopg.connect(**config) as conn,conn.cursor() as cur:
    cur.execute(sql.SQL('CREATE ROLE bio3514_auth LOGIN PASSWORD {}').format(sql.Literal(os.environ['DB_AUTH_PASSWORD'])))
    cur.execute('GRANT USAGE ON SCHEMA public TO bio3514_auth')
    cur.execute('GRANT SELECT (id,username,password_hash,role) ON app_user TO bio3514_auth')
    cur.execute("INSERT INTO app_user(username,password_hash,role) VALUES ('owner','test','maintainer'),('other','test','maintainer'),('reader','test','reader') RETURNING id")
    owner,other,reader=[r[0] for r in cur.fetchall()]
    cur.execute("INSERT INTO species VALUES (9606,'Homo sapiens')")
    cur.execute("INSERT INTO gene(namespace,external_id,species_id,symbol) VALUES ('NCBI Gene','1',9606,'A'),('NCBI Gene','2',9606,'B'),('NCBI Gene','3',9606,'C'),('NCBI Gene','4',9606,' =SUM(1,1)') RETURNING id")
    a,b,c,formula=[r[0] for r in cur.fetchall()]
    cur.execute("INSERT INTO import_failure(snapshot_name,error_type,reason) VALUES ('fixture.gz','ValueError','invalid fixture')")

client=app.test_client(); headers={'X-CSRF-Token':'test-csrf'}
assert client.get('/api/v1/gene-sets').status_code==401
assert client.get('/api/v1/import-failures').status_code==401
assert client.get('/api/v1/gene-sets/1/export').status_code==401
# Session injection exercises authorization and set behavior without submitting a login.
def identity(user_id,role='maintainer'):
    with client.session_transaction() as s:
        s.clear(); s.update(user_id=user_id,username='test',role=role,csrf_token='test-csrf')
identity(reader,'reader'); assert client.get('/api/v1/gene-sets').status_code==403
assert client.get('/api/v1/import-failures').status_code==403
assert client.get('/api/v1/gene-sets/1/export').status_code==403
identity(owner)
assert client.get('/api/v1/import-failures').json['items'][0]['reason']=='invalid fixture'
assert client.post('/api/v1/gene-sets',json={'name':'A'}).status_code==403
assert client.post('/api/v1/gene-sets',headers=headers,json={'name':' '}).status_code==400
r=client.post('/api/v1/gene-sets',headers=headers,json={'name':'A'}); assert r.status_code==201,r.json
left=r.json['id']; assert r.json['version']==1
assert client.post('/api/v1/gene-sets',headers=headers,json={'name':'A'}).status_code==409
r=client.post('/api/v1/gene-sets',headers=headers,json={'name':'B'}); assert r.status_code==201
right=r.json['id']
empty=client.get(f'/api/v1/gene-sets/{right}/export'); assert empty.status_code==200 and empty.data.startswith(b'\xef\xbb\xbf')
assert list(csv.reader(io.StringIO(empty.data.decode('utf-8-sig'),newline='')))==[['gene_id','namespace','external_id','symbol']]
r=client.post(f'/api/v1/gene-sets/{left}/members',headers=headers,json={'version':1,'gene_ids':[a,999999]}); assert r.status_code==400
assert client.get(f'/api/v1/gene-sets/{left}').json['members']==[]
r=client.post(f'/api/v1/gene-sets/{left}/members',headers=headers,json={'version':1,'gene_ids':[a,b,b]}); assert r.status_code==200 and r.json['added']==2 and r.json['version']==2,r.json
r=client.post(f'/api/v1/gene-sets/{left}/members',headers=headers,json={'version':2,'gene_ids':[a]}); assert r.json['added']==0 and r.json['version']==2
assert client.post(f'/api/v1/gene-sets/{left}/members',headers=headers,json={'version':1,'gene_ids':[c]}).status_code==409
r=client.post(f'/api/v1/gene-sets/{right}/members',headers=headers,json={'version':1,'gene_ids':[b,c]}); assert r.json['added']==2
r=client.get(f'/api/v1/gene-sets/{left}/comparison?other={right}'); assert r.status_code==200,r.json
assert [x['symbol'] for x in r.json['intersection']]==['B']
assert {x['symbol'] for x in r.json['union']}=={'A','B','C'}
assert [x['symbol'] for x in r.json['left_only']]==['A'] and [x['symbol'] for x in r.json['right_only']]==['C']
exported=client.get(f'/api/v1/gene-sets/{left}/export')
assert exported.status_code==200 and exported.mimetype=='text/csv' and 'attachment;' in exported.headers['Content-Disposition']
assert exported.headers['Cache-Control']=='private, no-store'
rows=list(csv.reader(io.StringIO(exported.data.decode('utf-8-sig'),newline='')))
assert rows==[['gene_id','namespace','external_id','symbol'],[str(a),'NCBI Gene','1','A'],[str(b),'NCBI Gene','2','B']]
r=client.delete(f'/api/v1/gene-sets/{left}/members/{a}',headers=headers,json={'version':2}); assert r.status_code==200 and r.json['version']==3
assert client.delete(f'/api/v1/gene-sets/{left}/members/{a}',headers=headers,json={'version':3}).status_code==404
r=client.post(f'/api/v1/gene-sets/{left}/members',headers=headers,json={'version':3,'gene_ids':[formula]}); assert r.status_code==200 and r.json['version']==4
rows=list(csv.reader(io.StringIO(client.get(f'/api/v1/gene-sets/{left}/export').data.decode('utf-8-sig'),newline='')))
assert rows[-1][-1]=="' =SUM(1,1)"
r=client.post('/api/v1/gene-sets',headers=headers,json={'name':'oversized'}); large=r.json['id']
with psycopg.connect(**config) as conn,conn.cursor() as cur:
    cur.execute("""INSERT INTO gene(namespace,external_id,species_id,symbol)
                   SELECT 'fixture-large',i::text,9606,'fixture' FROM generate_series(1,1001) AS i""")
    cur.execute("INSERT INTO gene_set_member(set_id,gene_id) SELECT %s,id FROM gene WHERE namespace='fixture-large'",(large,))
assert client.get(f'/api/v1/gene-sets/{large}/export').status_code==409
r=client.post('/api/v1/gene-sets',headers=headers,json={'name':'manage'}); assert r.status_code==201
manage=r.json['id']
assert client.post(f'/api/v1/gene-sets/{manage}/members',headers=headers,json={'version':1,'gene_ids':[a]}).json['version']==2
assert client.patch(f'/api/v1/gene-sets/{manage}',headers=headers,json={'version':1,'name':'renamed'}).status_code==409
assert client.patch(f'/api/v1/gene-sets/{manage}',headers=headers,json={'version':2,'name':'A'}).status_code==409
assert client.patch(f'/api/v1/gene-sets/{manage}',json={'version':2,'name':'renamed'}).status_code==403
r=client.patch(f'/api/v1/gene-sets/{manage}',headers=headers,json={'version':2,'name':'renamed'}); assert r.status_code==200 and r.json['version']==3
r=client.patch(f'/api/v1/gene-sets/{manage}',headers=headers,json={'version':3,'name':'renamed'}); assert r.status_code==200 and r.json['version']==3
assert client.delete(f'/api/v1/gene-sets/{manage}',json={'version':3}).status_code==403
identity(other)
assert client.get(f'/api/v1/gene-sets/{left}').status_code==404
assert client.get(f'/api/v1/gene-sets/{left}/export').status_code==404
assert client.post(f'/api/v1/gene-sets/{left}/members',headers=headers,json={'version':3,'gene_ids':[c]}).status_code==404
assert client.patch(f'/api/v1/gene-sets/{manage}',headers=headers,json={'version':3,'name':'stolen'}).status_code==404
assert client.delete(f'/api/v1/gene-sets/{manage}',headers=headers,json={'version':3}).status_code==404
identity(owner)
assert client.delete(f'/api/v1/gene-sets/{manage}',headers=headers,json={'version':2}).status_code==409
assert client.get(f'/api/v1/gene-sets/{manage}').json['members'][0]['id']==a
assert client.delete(f'/api/v1/gene-sets/{manage}',headers=headers,json={'version':3}).status_code==200
assert client.get(f'/api/v1/gene-sets/{manage}').status_code==404
history=client.get('/api/v1/gene-sets/history')
assert history.status_code==200
events=[item for item in history.json['items'] if item['set_id']==manage]
assert [item['action'] for item in events]==['delete','rename','add_members','create']
assert events[0]['details']['gene_ids']==[a]
identity(other)
assert not any(item['set_id']==manage for item in client.get('/api/v1/gene-sets/history').json['items'])
identity(owner)
r=client.post('/api/v1/gene-sets',headers=headers,json={'name':'concurrency'})
concurrent_set=r.json['id']
barrier=Barrier(2)
def concurrent_add(gene_id):
    worker=app.test_client()
    with worker.session_transaction() as s:
        s.update(user_id=owner,username='test',role='maintainer',csrf_token='test-csrf')
    barrier.wait(timeout=10)
    return worker.post(f'/api/v1/gene-sets/{concurrent_set}/members',headers=headers,
                       json={'version':1,'gene_ids':[gene_id]}).status_code
with ThreadPoolExecutor(max_workers=2) as pool:
    statuses=list(pool.map(concurrent_add,[a,b]))
assert sorted(statuses)==[200,409], statuses
assert len(client.get(f'/api/v1/gene-sets/{concurrent_set}').json['members'])==1
with psycopg.connect(**config) as conn:
    conn.execute('REVOKE INSERT ON gene_set_history FROM bio3514_sets')
assert client.post('/api/v1/gene-sets',headers=headers,json={'name':'must-roll-back'}).status_code==503
with psycopg.connect(**config) as conn:
    assert conn.execute("SELECT count(*) FROM gene_set WHERE name='must-roll-back'").fetchone()[0]==0
    conn.execute('GRANT INSERT ON gene_set_history TO bio3514_sets')
with psycopg.connect(**config) as conn,conn.cursor() as cur:
    cur.execute('SELECT count(*) FROM gene WHERE id=%s',(a,)); assert cur.fetchone()[0]==1
    cur.execute('SELECT count(*) FROM gene_set_member WHERE set_id=%s',(manage,)); assert cur.fetchone()[0]==0
try:
    from sets import db
    with db() as conn, conn.cursor() as cur: cur.execute("DELETE FROM gene")
except psycopg.errors.InsufficientPrivilege: pass
else: raise AssertionError('Set role was allowed to delete genes')
print('Gene-set checks passed, including rename, delete, ownership, conflicts, rollback and export.')
