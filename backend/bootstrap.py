"""Initialize database roles, maintainer and bundled snapshots for the Compose deployment."""
import os
import runpy
from pathlib import Path
import psycopg

root = Path(__file__).resolve().parent.parent
for script in ('setup_reader.py', 'setup_auth.py', 'setup_sets.py'):
    runpy.run_path(str(root / 'backend' / script), run_name='__main__')

from import_snapshot import import_snapshot

with psycopg.connect(host=os.environ['DB_HOST'], port=os.environ['POSTGRES_PORT'],
                     dbname='bio3514', user='bio3514_admin',
                     password=os.environ['POSTGRES_PASSWORD']) as connection:
    for name in ('snapshot.json.gz', 'snapshot_audited.json.gz'):
        import_snapshot(connection, root / 'data' / name)
