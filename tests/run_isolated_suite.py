"""Run database integration tests in a new disposable PostgreSQL container only."""
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psycopg
from psycopg import sql

root = Path(__file__).resolve().parents[1]
name = 'bio3514-tests-' + secrets.token_hex(6)
password = secrets.token_hex(24)
with socket.socket() as s:
    s.bind(('127.0.0.1', 0))
    port = s.getsockname()[1]
env = os.environ.copy()
env.update(POSTGRES_PASSWORD=password, POSTGRES_PORT=str(port), DB_HOST='127.0.0.1',
           DB_READER_PASSWORD=secrets.token_hex(24), DB_AUTH_PASSWORD=secrets.token_hex(24),
           DB_SETS_PASSWORD=secrets.token_hex(24), FLASK_SECRET_KEY=secrets.token_hex(24),
           MAINTAINER_PASSWORD=secrets.token_hex(24),
           DATABASE_URL=f'postgresql://postgres:{password}@127.0.0.1:{port}/bio3514')
pg = dict(host='127.0.0.1', port=port, user='postgres', password=password)
started = False
def run(*args):
    subprocess.run([sys.executable, *args], cwd=root, env=env, check=True)
def reset():
    with psycopg.connect(**pg, dbname='postgres', autocommit=True) as conn:
        conn.execute('DROP DATABASE IF EXISTS bio3514 WITH (FORCE)')
        for role in ('bio3514_reader','bio3514_auth','bio3514_sets'):
            conn.execute(sql.SQL('DROP ROLE IF EXISTS {}').format(sql.Identifier(role)))
        conn.execute('CREATE DATABASE bio3514')
    with psycopg.connect(**pg, dbname='bio3514', autocommit=True) as conn:
        for script in ('database/001_schema.sql','database/002_mapping_audit.sql','database/003_set_history.sql','database/004_import_failure.sql'):
            conn.execute((root/script).read_text(encoding='utf-8'))
def backup_restore():
    reset()
    run('backend/import_snapshot.py')
    with psycopg.connect(**pg,dbname='bio3514') as conn:
        conn.execute("INSERT INTO app_user(username,password_hash,role) VALUES ('backup-fixture','test-hash','maintainer')")
        conn.execute("INSERT INTO gene_set(owner_id,name) SELECT id,'backup-fixture-set' FROM app_user WHERE username='backup-fixture'")
        conn.execute("INSERT INTO gene_set_member(set_id,gene_id) SELECT s.id,g.id FROM gene_set s CROSS JOIN gene g WHERE s.name='backup-fixture-set' AND g.external_id='440672'")
        conn.execute("INSERT INTO gene_set(owner_id,name) SELECT id,n FROM app_user CROSS JOIN (VALUES ('fixture-A'),('fixture-B')) AS names(n) WHERE username='backup-fixture'")
        conn.execute("INSERT INTO gene_set_member(set_id,gene_id) SELECT s.id,g.id FROM gene_set s CROSS JOIN (SELECT id,row_number() OVER (ORDER BY id) AS n FROM gene) g WHERE (s.name='fixture-A' AND g.n IN (1,2)) OR (s.name='fixture-B' AND g.n IN (2,3))")
    run('tests/collect_query_evidence.py')
    run('tests/collect_dictionary.py')
    with tempfile.TemporaryDirectory(prefix='bio3514-backup-') as tmp:
        archive=Path(tmp)/'backup.dump'
        with archive.open('wb') as out:
            subprocess.run(['docker','exec',name,'pg_dump','-U','postgres','-d','bio3514','-Fc'],env=env,stdout=out,check=True)
        with psycopg.connect(**pg,dbname='postgres',autocommit=True) as conn:
            conn.execute('CREATE DATABASE restore_check')
        with archive.open('rb') as src:
            subprocess.run(['docker','exec','-i',name,'pg_restore','-U','postgres','-d','restore_check','--no-owner','--no-privileges'],env=env,stdin=src,check=True)
        with psycopg.connect(**pg,dbname='restore_check') as conn:
            assert conn.execute('SELECT count(*) FROM annotation').fetchone()[0] == 768
            assert conn.execute("SELECT count(*) FROM gene_set_member m JOIN gene_set s ON s.id=m.set_id JOIN gene g ON g.id=m.gene_id WHERE s.name='backup-fixture-set' AND g.external_id='440672'").fetchone()[0] == 1
            assert conn.execute("SELECT count(*) FROM app_user WHERE username='backup-fixture'").fetchone()[0] == 1
        print('Backup and restore passed: annotations, test account, set and membership.',flush=True)

def schema_checks():
    reset()
    with psycopg.connect(**pg,dbname='bio3514',autocommit=True) as conn:
        conn.execute((root/'tests/schema_smoke.sql').read_text(encoding='utf-8'))
    with psycopg.connect(**pg,dbname='postgres',autocommit=True) as conn:
        conn.execute('DROP DATABASE bio3514 WITH (FORCE)')
        conn.execute('CREATE DATABASE bio3514')
    with psycopg.connect(**pg,dbname='bio3514',autocommit=True) as conn:
        conn.execute((root/'database/001_schema.sql').read_text(encoding='utf-8'))
        conn.execute("INSERT INTO source(name,url) VALUES ('legacy','https://example.org')")
        conn.execute("INSERT INTO import_batch(source_id,retrieved_at,sha256,status) VALUES (1,now(),repeat('a',64),'completed')")
        conn.execute((root/'database/002_mapping_audit.sql').read_text(encoding='utf-8'))
        conn.execute((root/'database/003_set_history.sql').read_text(encoding='utf-8'))
        conn.execute((root/'database/004_import_failure.sql').read_text(encoding='utf-8'))
        assert conn.execute('SELECT mapping_audit_status,candidates_examined FROM import_batch').fetchone()==('not_recorded',None)
        try:
            conn.execute("UPDATE import_batch SET mapping_audit_status='complete',candidates_returned=5,candidates_examined=1,candidates_unexamined=1,mapping_query='fixture'")
        except psycopg.errors.CheckViolation:
            pass
        else:
            raise AssertionError('Invalid migration audit counts were accepted')
    print('Schema constraints and migration of legacy unknowns passed.',flush=True)

try:
    subprocess.run(['docker','run','-d','--rm','--name',name,'-p',f'127.0.0.1:{port}:5432',
                    '-e','POSTGRES_PASSWORD','-e','POSTGRES_DB=bio3514','postgres:17'],
                   env=env,cwd=root,check=True,stdout=subprocess.DEVNULL)
    started=True
    for _ in range(50):
        try:
            with psycopg.connect(**pg,dbname='postgres',connect_timeout=2,autocommit=True) as conn:
                conn.execute(sql.SQL('CREATE ROLE bio3514_admin LOGIN SUPERUSER PASSWORD {}').format(sql.Literal(password)))
            break
        except psycopg.OperationalError:
            time.sleep(1)
    else:
        raise RuntimeError('Disposable PostgreSQL did not start')
    cases=[('test_import.py',[]),
           ('test_read_api.py',['reader','snapshot']),
           ('test_auth.py',['auth']),
           ('test_sets.py',['sets']),
           ('test_go_intersection.py',[]),
           ('test_statistics.py',[]),
           ('test_import_reports.py',[]),
           ('test_mapping_audit.py',['reader']),
           ('test_snapshot_selection.py',['reader'])]
    for test,setup in cases:
        print('Running',test,flush=True)
        reset()
        for step in setup:
            if step=='snapshot': run('backend/import_snapshot.py')
            else: run('backend/setup_'+step+'.py')
        run('tests/'+test)
    schema_checks()
    backup_restore()
    print('All isolated database checks passed.',flush=True)
finally:
    if started:
        subprocess.run(['docker','stop',name],env=env,cwd=root,check=True,stdout=subprocess.DEVNULL)
