"""Provision the local authentication role and initial maintainer without resetting existing accounts."""
import os
import psycopg
from psycopg import sql
from werkzeug.security import generate_password_hash

with psycopg.connect(host=os.environ.get('DB_HOST','127.0.0.1'), port=os.environ.get('POSTGRES_PORT','55432'), dbname='bio3514', user='bio3514_admin', password=os.environ['POSTGRES_PASSWORD']) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM pg_roles WHERE rolname='bio3514_auth'")
        password=sql.Literal(os.environ['DB_AUTH_PASSWORD'])
        if cur.fetchone() is None:
            cur.execute(sql.SQL('CREATE ROLE bio3514_auth LOGIN PASSWORD {}').format(password))
        else:
            cur.execute(sql.SQL('ALTER ROLE bio3514_auth LOGIN PASSWORD {}').format(password))
        cur.execute('REVOKE ALL ON ALL TABLES IN SCHEMA public FROM bio3514_auth')
        cur.execute('GRANT USAGE ON SCHEMA public TO bio3514_auth')
        cur.execute('GRANT SELECT (id,username,password_hash,role) ON app_user TO bio3514_auth')
        cur.execute("SELECT 1 FROM app_user WHERE username='maintainer'")
        if cur.fetchone() is None:
            cur.execute("INSERT INTO app_user(username,password_hash,role) VALUES ('maintainer',%s,'maintainer')", (generate_password_hash(os.environ['MAINTAINER_PASSWORD']),))
            print('Initial maintainer created; credentials are in the local .env file.')
        else:
            print('Maintainer already exists; existing password was not changed.')
print('Authentication role configured.')
