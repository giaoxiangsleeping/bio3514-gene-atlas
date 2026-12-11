"""Run against a disposable database after applying schema; checks import, repeat, rollback."""
import gzip, json, os, sys, tempfile
from pathlib import Path
import psycopg
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from import_snapshot import import_snapshot, SNAPSHOT

with psycopg.connect(os.environ['DATABASE_URL']) as conn:
    assert import_snapshot(conn) is True
    assert import_snapshot(conn) is False
    with conn.cursor() as c:
        for table, expected in [('gene',200),('protein',200),('annotation',768),('go_term',229),('import_batch',2)]:
            c.execute('SELECT count(*) FROM ' + table)
            assert c.fetchone()[0] == expected, table
        c.execute('SELECT count(*) FROM annotation WHERE is_not')
        assert c.fetchone()[0] == 4
    conn.commit()
    with gzip.open(SNAPSHOT,'rt',encoding='utf-8') as f: bad=json.load(f)
    bad['annotations'][-1]['goId']='GO:9999999'
    with tempfile.TemporaryDirectory() as directory:
        broken=Path(directory)/'invalid.json.gz'
        with gzip.open(broken,'wt',encoding='utf-8') as f: json.dump(bad,f)
        try:
            import_snapshot(conn,broken)
        except psycopg.IntegrityError:
            pass
        else:
            raise AssertionError('Invalid annotation was accepted')
    with conn.cursor() as c:
        c.execute('SELECT count(*) FROM import_batch')
        assert c.fetchone()[0] == 2, 'Failed import left batch rows behind'
        c.execute('SELECT count(*) FROM annotation')
        assert c.fetchone()[0] == 768, 'Failed import changed annotations'
        c.execute("SELECT count(*) FROM import_failure WHERE snapshot_name='invalid.json.gz' AND error_type='ForeignKeyViolation' AND length(reason)>0")
        assert c.fetchone()[0] == 1, 'Failed import reason was not retained'
    conn.commit()
    with tempfile.TemporaryDirectory() as directory:
        missing=Path(directory)/'missing.json.gz'
        try: import_snapshot(conn,missing)
        except FileNotFoundError: pass
        else: raise AssertionError('Missing snapshot was accepted')
        with conn.cursor() as c:
            c.execute("SELECT sha256,reason FROM import_failure WHERE snapshot_name='missing.json.gz'")
            digest,reason=c.fetchone()
            assert digest is None and directory not in reason
    print('Import checks passed: counts, NOT, repeat, rollback and failure audit.')
