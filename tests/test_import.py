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
    print('Import checks passed: counts, NOT, repeat and rollback.')
