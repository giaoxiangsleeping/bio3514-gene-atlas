"""Audit migration and importer checks against a disposable database only."""
import gzip,json,os,sys,tempfile
from pathlib import Path
import psycopg
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from import_snapshot import import_snapshot, SNAPSHOT
from app import app
AUDITED=SNAPSHOT.with_name('snapshot_audited.json.gz')
with gzip.open(AUDITED,'rt',encoding='utf-8') as f: data=json.load(f)
audit=data['mapping_audit']
with psycopg.connect(os.environ['DATABASE_URL']) as conn:
    assert import_snapshot(conn,SNAPSHOT) is True
    assert import_snapshot(conn,AUDITED) is True
    assert import_snapshot(conn,AUDITED) is False
    with conn.cursor() as cur:
        cur.execute("SELECT mapping_audit_status,count(*) FROM import_batch GROUP BY mapping_audit_status ORDER BY mapping_audit_status")
        assert dict(cur.fetchall())=={'complete':1,'not_applicable':1,'not_recorded':2}
        cur.execute('SELECT accession,reason FROM import_unmapped')
        assert cur.fetchall()==[(audit['unmapped'][0]['accession'],audit['unmapped'][0]['reason'])]
    conn.commit()
    broken=json.loads(json.dumps(data));broken['mapping_audit']['candidates_examined']+=1
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/'bad.json.gz'
        with gzip.open(f,'wt',encoding='utf-8') as stream:json.dump(broken,stream)
        try:import_snapshot(conn,f)
        except ValueError:pass
        else:raise AssertionError('Inconsistent audit accepted')
    with conn.cursor() as cur:
        cur.execute('SELECT count(*) FROM import_batch'); assert cur.fetchone()[0]==4
    conn.commit()
client=app.test_client()
old=client.get('/api/v1/import-batches/1').json
assert old['unmapped']['status']=='not_recorded' and old['unmapped']['total'] is None
new=client.get('/api/v1/import-batches/3').json
assert new['batch']['candidates_returned']==500 and new['batch']['candidates_examined']==201 and new['batch']['candidates_unexamined']==299
assert new['unmapped']['status']=='complete' and new['unmapped']['total']==1
assert new['unmapped']['items'][0]['accession']=='A0A1B0GTR3'
assert client.get('/api/v1/import-batches/4').json['unmapped']['status']=='not_applicable'
assert client.get('/api/v1/import-batches/3?unmapped_page=0').status_code==400
print('Mapping audit checks passed: old unknown, scoped exclusions, idempotence, invalid metadata, and API.')
