"""Verify a freshly rebuilt disposable database through its public and authenticated APIs."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from app import app

client = app.test_client()
assert client.get('/api/v1/health').get_json()['status'] == 'ok'
snapshots = client.get('/api/v1/snapshots').get_json()['items']
assert len(snapshots) == 2
for snapshot in snapshots:
    batch = snapshot['quickgo_id']
    result = client.get(f'/api/v1/genes?snapshot={batch}').get_json()
    assert result['total'] == 200
    result = client.get(f'/api/v1/statistics/annotations?snapshot={batch}').get_json()
    assert result['totals']['annotations'] == 764
response = client.post('/api/v1/auth/login', json={
    'username': 'maintainer', 'password': os.environ['MAINTAINER_PASSWORD']
})
assert response.status_code == 200
token = response.get_json()['csrf_token']
response = client.post('/api/v1/gene-sets', json={'name': 'rebuild-check'},
                       headers={'X-CSRF-Token': token})
assert response.status_code == 201
assert client.get('/api/v1/gene-sets').get_json()['items'][0]['name'] == 'rebuild-check'
print('Rebuild verified: two snapshots, public queries, authentication and set creation.')
