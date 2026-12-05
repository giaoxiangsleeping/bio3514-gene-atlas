"""Integration checks for the local login flow; no database writes."""
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import psycopg
from app import app, auth_connect

client=app.test_client()
assert client.get('/api/v1/auth/session').status_code == 401
assert client.post('/api/v1/auth/login',json={'username':'maintainer','password':'incorrect'}).status_code == 401
assert client.post('/api/v1/auth/login',json={'username':'unknown','password':'incorrect'}).status_code == 401
assert client.post('/api/v1/auth/login',json={'username':[],'password':'x'}).status_code == 400
response=client.post('/api/v1/auth/login',json={'username':'maintainer','password':os.environ['MAINTAINER_PASSWORD']})
assert response.status_code == 200 and response.json['role'] == 'maintainer'
token=response.json['csrf_token']
cookie=response.headers['Set-Cookie']
assert 'HttpOnly' in cookie and 'SameSite=Strict' in cookie
assert client.get('/api/v1/auth/session').json['username'] == 'maintainer'
assert client.post('/api/v1/auth/logout').status_code == 403
assert client.post('/api/v1/auth/logout',headers={'X-CSRF-Token':'wrong'}).status_code == 403
assert client.post('/api/v1/auth/logout',headers={'X-CSRF-Token':token}).status_code == 200
assert client.get('/api/v1/auth/session').status_code == 401
try:
    with auth_connect() as conn, conn.cursor() as cur:
        cur.execute("UPDATE app_user SET role='maintainer'")
except psycopg.errors.InsufficientPrivilege:
    pass
else:
    raise AssertionError('Authentication database role must not write users')
print('Authentication, session, CSRF, and database privilege checks passed.')
