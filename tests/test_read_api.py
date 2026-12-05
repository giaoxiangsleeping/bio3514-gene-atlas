"""Integration tests against the project database; no persistent writes."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app import app, connect
import psycopg

client=app.test_client()
r=client.get('/api/v1/health'); assert r.status_code==200 and r.json['status']=='ok'
snapshots=client.get('/api/v1/snapshots').json['items']; assert snapshots
baseline=snapshots[-1]['quickgo_id']
r=client.get(f'/api/v1/genes?q=NUDT4B&species=9606&snapshot={baseline}'); assert r.status_code==200 and r.json['total']==1
row=r.json['items'][0]; assert row['external_id']=='440672'
r=client.get(f"/api/v1/genes/{row['id']}?snapshot={baseline}"); assert r.status_code==200 and any(x['accession']=='A0A024RBG1' for x in r.json['proteins'])
r=client.get(f'/api/v1/proteins/A0A024RBG1/annotations?page_size=100&snapshot={baseline}'); assert r.status_code==200 and any(x['go_id']=='GO:0005515' and x['reference']=='PMID:33961781' for x in r.json['items'])
r=client.get(f'/api/v1/genes?q=NUDT4B&go=GO:0005515&snapshot={baseline}'); assert r.status_code==200 and r.json['total']==1
assert client.get('/api/v1/genes?go=invalid').status_code==400
assert client.get('/api/v1/genes?page_size=101').status_code==400
assert client.get('/api/v1/genes?species=oops').status_code==400
assert client.get('/api/v1/genes/999999999').status_code==404
assert client.get('/api/v1/proteins/NOTFOUND/annotations').status_code==404
assert client.get('/api/v1/genes?q=unlikely-no-such-gene').json['total']==0
assert len(client.get('/api/v1/genes?page=2&page_size=3').json['items'])==3
try:
    with connect() as conn, conn.cursor() as cur:
        cur.execute("INSERT INTO species VALUES (123456789, 'must fail')")
except psycopg.errors.InsufficientPrivilege:
    pass
else:
    raise AssertionError('reader was able to insert')
print('Read-only API integration checks passed.')
