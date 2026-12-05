"""Verify snapshot selection against a disposable database with distinct versions."""
import gzip,json,os,sys,tempfile
from pathlib import Path
import psycopg
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from import_snapshot import import_snapshot,SNAPSHOT
from app import app

with gzip.open(SNAPSHOT,'rt',encoding='utf-8') as f: old=json.load(f)
modified=json.loads(json.dumps(old))
removed=modified['entries'].pop()
removed_id=[x['id'] for x in removed['uniProtKBCrossReferences'] if x['database']=='GeneID'][0]
removed_accession=removed['primaryAccession']
modified['annotations']=[x for x in modified['annotations'] if x['geneProductId']!='UniProtKB:'+removed_accession]
pos=next(i for i,x in enumerate(modified['annotations']) if x['geneProductId']=='UniProtKB:A0A024RBG1' and x['reference']=='PMID:33961781')
modified['annotations'].pop(pos)
modified['retrieved_at']='2030-01-01T00:00:00+00:00'
with psycopg.connect(os.environ['DATABASE_URL']) as conn:
    assert import_snapshot(conn,SNAPSHOT)
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'different.json.gz'
        with gzip.open(p,'wt',encoding='utf-8') as f:json.dump(modified,f)
        assert import_snapshot(conn,p)
client=app.test_client()
r=client.get('/api/v1/snapshots'); assert r.status_code==200 and [x['quickgo_id'] for x in r.json['items']]==[4,2]
old_version=client.get('/api/v1/genes?snapshot=2&page_size=1'); assert old_version.json['total']==200
new_version=client.get('/api/v1/genes?page_size=1'); assert new_version.json['total']==199
assert client.get(f'/api/v1/genes?q={removed_id}&snapshot=2').json['total']==1
assert client.get(f'/api/v1/genes?q={removed_id}&snapshot=4').json['total']==0
row=client.get(f'/api/v1/genes?q={removed_id}&snapshot=2').json['items'][0]
assert client.get(f"/api/v1/genes/{row['id']}?snapshot=2").status_code==200
assert client.get(f"/api/v1/genes/{row['id']}?snapshot=4").status_code==404
old_ann=client.get('/api/v1/proteins/A0A024RBG1/annotations?snapshot=2&page_size=100').json
new_ann=client.get('/api/v1/proteins/A0A024RBG1/annotations?snapshot=4&page_size=100').json
assert old_ann['total']==12 and new_ann['total']==11
assert any(x['reference']=='PMID:33961781' for x in old_ann['items'])
assert not any(x['reference']=='PMID:33961781' for x in new_ann['items'])
assert client.get('/api/v1/statistics/annotations?snapshot=2').json['totals']['annotations']==764
assert client.get('/api/v1/statistics/annotations?snapshot=4').json['totals']['annotations']<764
assert client.get('/api/v1/genes?snapshot=bad').status_code==400
assert client.get('/api/v1/genes?snapshot=99999').status_code==404
assert client.get('/api/v1/proteins/A0A024RBG1/annotations?snapshot=99999').status_code==404
print('Snapshot checks passed: paired versions, default selection, filtering, detail, statistics and missing versions.')
