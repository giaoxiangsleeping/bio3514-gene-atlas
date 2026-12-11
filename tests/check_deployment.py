"""Build and smoke-test an isolated Compose deployment; never touches the user's project volume."""
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

root = Path(__file__).resolve().parents[1]
project = 'bio3514-check-' + secrets.token_hex(6)
with socket.socket() as sock:
    sock.bind(('127.0.0.1', 0))
    port = sock.getsockname()[1]
values = {key: secrets.token_hex(32) for key in (
    'POSTGRES_PASSWORD', 'DB_READER_PASSWORD', 'DB_AUTH_PASSWORD',
    'DB_SETS_PASSWORD', 'FLASK_SECRET_KEY', 'MAINTAINER_PASSWORD')}
values['WEB_PORT'] = str(port)
env = os.environ.copy()
env.update(values)

with tempfile.TemporaryDirectory(prefix=project) as tmp:
    env_file = Path(tmp) / 'test.env'
    env_file.write_text(''.join(f'{key}={value}\n' for key, value in values.items()), encoding='utf-8')
    cmd = ['docker', 'compose', '-p', project, '--env-file', str(env_file), '-f', 'compose.deploy.yaml']
    def compose(*args, **kwargs):
        return subprocess.run(cmd + list(args), cwd=root, env=env, check=True, **kwargs)
    try:
        compose('up', '--build', '-d')
        url = f'http://127.0.0.1:{port}'
        for _ in range(45):
            try:
                with urlopen(url + '/api/v1/health', timeout=2) as r:
                    if json.load(r)['status'] == 'ok':
                        break
            except (URLError, KeyError, TimeoutError):
                time.sleep(1)
        else:
            raise RuntimeError('Deployment did not become ready')
        with urlopen(url + '/api/v1/genes?q=NUDT4B') as r:
            assert json.load(r)['total'] == 1
        for _ in range(2):
            subprocess.run([sys.executable,'tools/apply_history_migration.py','--project',project],
                           cwd=root,env=env,check=True)
        archive=Path(tmp)/'database.dump'
        for action in (['backup',str(archive)], ['restore',str(archive),'restore_check']):
            subprocess.run([sys.executable,'tools/database_backup.py','--project',project,*action],
                           cwd=root,env=env,check=True)
        restored=compose('exec','-T','db','psql','-U','bio3514_admin','-d','restore_check',
                         '-Atc','SELECT count(*) FROM gene',stdout=subprocess.PIPE,text=True)
        assert restored.stdout.strip()=='200'
        with urlopen(url + '/route-for-refresh') as r:
            assert r.status == 200 and 'text/html' in r.headers['Content-Type']
        try:
            urlopen(url + '/api/v1/does-not-exist')
        except HTTPError as exc:
            assert exc.code == 404 and 'application/json' in exc.headers['Content-Type']
        else:
            raise AssertionError('Unknown API returned a frontend page')
        compose('stop', 'api')
        try:
            urlopen(url + '/api/v1/health')
        except HTTPError as exc:
            assert exc.code in (502, 503, 504)
        else:
            raise AssertionError('Unavailable API was masked by the frontend')
        print('Deployment checks passed: initialization, backup/restore tool, Nginx, API proxy, SPA refresh and gateway error.')
    finally:
        try:
            compose('down', '-v', '--remove-orphans')
        except subprocess.CalledProcessError:
            print('Cleanup failed for temporary project:', project, file=sys.stderr)
            raise
