"""Owner-scoped gene-set API. All writes use optimistic versions and row locks."""
import os
import secrets
import csv
import io
from functools import wraps
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from flask import Blueprint, Response, current_app, jsonify, request, session

bp = Blueprint('sets', __name__, url_prefix='/api/v1/gene-sets')

def db():
    return psycopg.connect(host=os.environ.get('DB_HOST','127.0.0.1'),port=os.environ.get('POSTGRES_PORT','55432'),dbname='bio3514',user='bio3514_sets',password=os.environ['DB_SETS_PASSWORD'],row_factory=dict_row)

def protected(write=False):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args,**kwargs):
            user_id = session.get('user_id')
            if not user_id: return jsonify(error='Authentication required'),401
            with current_app.extensions['auth_connect']() as conn, conn.cursor() as cur:
                cur.execute('SELECT role FROM app_user WHERE id=%s',(user_id,))
                row=cur.fetchone()
            if not row or row['role'] != 'maintainer': return jsonify(error='Maintainer access required'),403
            if write:
                token=request.headers.get('X-CSRF-Token','')
                expected=session.get('csrf_token','')
                if not token.isascii() or not expected or not secrets.compare_digest(token,expected): return jsonify(error='Invalid CSRF token'),403
            return fn(user_id,*args,**kwargs)
        return wrapper
    return decorator

def json_object():
    body=request.get_json(silent=True)
    if not isinstance(body,dict): raise ValueError('Expected a JSON object')
    return body

def expected_version(body):
    value=body.get('version')
    if type(value) is not int or value<1 or value>2147483646: raise ValueError('version must be a positive integer')
    return value

def locked_set(cur, set_id, user_id):
    cur.execute('SELECT id,name,version FROM gene_set WHERE id=%s AND owner_id=%s FOR UPDATE',(set_id,user_id))
    return cur.fetchone()

def record_history(cur, user_id, set_id, action, version, details):
    cur.execute('INSERT INTO gene_set_history(owner_id,set_id,action,version,details) VALUES (%s,%s,%s,%s,%s)',
                (user_id,set_id,action,version,Jsonb(details)))

@bp.get('/history')
@protected()
def history(user_id):
    with db() as conn, conn.cursor() as cur:
        cur.execute('SELECT id,set_id,action,version,details,created_at FROM gene_set_history WHERE owner_id=%s ORDER BY id DESC LIMIT 200',(user_id,))
        rows=cur.fetchall()
    return jsonify(items=rows,limit=200)

@bp.get('')
@protected()
def list_sets(user_id):
    with db() as conn,conn.cursor() as cur:
        cur.execute('''SELECT s.id,s.name,s.version,s.created_at,count(m.gene_id) AS member_count
           FROM gene_set s LEFT JOIN gene_set_member m ON m.set_id=s.id WHERE s.owner_id=%s
           GROUP BY s.id ORDER BY s.id LIMIT 500''',(user_id,))
        rows=cur.fetchall()
    return jsonify(items=rows,limit=500)

@bp.post('')
@protected(write=True)
def create_set(user_id):
    body=json_object(); name=body.get('name')
    if not isinstance(name,str) or not 1<=len(name.strip())<=100: raise ValueError('name must contain 1–100 characters')
    try:
        with db() as conn,conn.cursor() as cur:
            cur.execute('INSERT INTO gene_set(owner_id,name) VALUES (%s,%s) RETURNING id,name,version,created_at',(user_id,name.strip()))
            result=cur.fetchone()
            record_history(cur,user_id,result['id'],'create',result['version'],{'name':result['name']})
    except psycopg.errors.UniqueViolation:
        return jsonify(error='A set with this name already exists'),409
    return jsonify(result),201

@bp.get('/<int:set_id>')
@protected()
def get_set(user_id,set_id):
    with db() as conn,conn.cursor() as cur:
        cur.execute('SELECT id,name,version,created_at FROM gene_set WHERE id=%s AND owner_id=%s',(set_id,user_id)); result=cur.fetchone()
        if not result: return jsonify(error='Set not found'),404
        cur.execute('''SELECT g.id,g.namespace,g.external_id,g.symbol FROM gene_set_member m JOIN gene g ON g.id=m.gene_id
                       WHERE m.set_id=%s ORDER BY g.namespace,g.external_id,g.id LIMIT 1000''',(set_id,))
        result['members']=cur.fetchall()
    return jsonify(result)

@bp.patch('/<int:set_id>')
@protected(write=True)
def rename_set(user_id,set_id):
    body=json_object(); version=expected_version(body); name=body.get('name')
    if not isinstance(name,str) or not 1<=len(name.strip())<=100:
        raise ValueError('name must contain 1–100 characters')
    name=name.strip()
    try:
        with db() as conn,conn.cursor() as cur:
            target=locked_set(cur,set_id,user_id)
            if not target: return jsonify(error='Set not found'),404
            if target['version']!=version: return jsonify(error='Set changed; refresh and retry',version=target['version']),409
            if target['name'] != name:
                old_name=target['name']
                cur.execute('UPDATE gene_set SET name=%s,version=version+1 WHERE id=%s RETURNING id,name,version', (name,set_id))
                target=cur.fetchone()
                record_history(cur,user_id,set_id,'rename',target['version'],{'old_name':old_name,'new_name':name})
    except psycopg.errors.UniqueViolation:
        return jsonify(error='A set with this name already exists'),409
    return jsonify(target)

@bp.delete('/<int:set_id>')
@protected(write=True)
def delete_set(user_id,set_id):
    version=expected_version(json_object())
    with db() as conn,conn.cursor() as cur:
        target=locked_set(cur,set_id,user_id)
        if not target: return jsonify(error='Set not found'),404
        if target['version']!=version: return jsonify(error='Set changed; refresh and retry',version=target['version']),409
        cur.execute('SELECT gene_id FROM gene_set_member WHERE set_id=%s ORDER BY gene_id',(set_id,))
        members=[row['gene_id'] for row in cur.fetchall()]
        record_history(cur,user_id,set_id,'delete',version,{'name':target['name'],'gene_ids':members})
        cur.execute('DELETE FROM gene_set WHERE id=%s AND owner_id=%s',(set_id,user_id))
    return jsonify(deleted=set_id)

def csv_safe(value):
    """Keep spreadsheet applications from treating external identifiers as formulas."""
    text='' if value is None else str(value)
    if text.startswith(('\t','\r','\n')) or text.lstrip(' \t\r\n').startswith(('=','+','-','@')):
        return "'"+text
    return text

@bp.get('/<int:set_id>/export')
@protected()
def export_set(user_id,set_id):
    with db() as conn,conn.cursor() as cur:
        cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        cur.execute('SELECT id,version FROM gene_set WHERE id=%s AND owner_id=%s',(set_id,user_id))
        target=cur.fetchone()
        if not target: return jsonify(error='Set not found'),404
        cur.execute('''SELECT g.id,g.namespace,g.external_id,g.symbol FROM gene_set_member m
                       JOIN gene g ON g.id=m.gene_id WHERE m.set_id=%s
                       ORDER BY g.namespace,g.external_id,g.id LIMIT 1001''',(set_id,))
        rows=cur.fetchall()
        if len(rows)>1000: return jsonify(error='Set exceeds export limit of 1000 genes'),409
    output=io.StringIO(newline='')
    writer=csv.writer(output,lineterminator='\r\n')
    writer.writerow(['gene_id','namespace','external_id','symbol'])
    for row in rows:
        writer.writerow([csv_safe(row['id']),csv_safe(row['namespace']),csv_safe(row['external_id']),csv_safe(row['symbol'])])
    body=('\ufeff'+output.getvalue()).encode('utf-8')
    response=Response(body,content_type='text/csv; charset=utf-8')
    response.headers['Content-Disposition']=f'attachment; filename="gene-set-{set_id}.csv"'
    response.headers['Cache-Control']='private, no-store'
    response.headers['X-Content-Type-Options']='nosniff'
    return response

@bp.post('/<int:set_id>/members')
@protected(write=True)
def add_members(user_id,set_id):
    body=json_object(); version=expected_version(body); ids=body.get('gene_ids')
    if not isinstance(ids,list) or not 1<=len(ids)<=100 or any(type(i) is not int or i<=0 or i>9223372036854775807 for i in ids):
        raise ValueError('gene_ids must contain 1–100 positive integer IDs')
    ids=list(dict.fromkeys(ids))
    with db() as conn,conn.cursor() as cur:
        target=locked_set(cur,set_id,user_id)
        if not target: return jsonify(error='Set not found'),404
        if target['version']!=version: return jsonify(error='Set changed; refresh and retry',version=target['version']),409
        cur.execute('SELECT id FROM gene WHERE id = ANY(%s)',(ids,)); existing={r['id'] for r in cur.fetchall()}
        missing=[i for i in ids if i not in existing]
        if missing: return jsonify(error='Unknown gene IDs',missing=missing),400
        cur.execute('SELECT count(*) AS count FROM gene_set_member WHERE set_id=%s',(set_id,)); current=cur.fetchone()['count']
        cur.execute('SELECT gene_id FROM gene_set_member WHERE set_id=%s AND gene_id=ANY(%s)',(set_id,ids)); prior={r['gene_id'] for r in cur.fetchall()}
        new=[i for i in ids if i not in prior]
        if current+len(new)>1000: return jsonify(error='A set may contain at most 1000 genes'),400
        for gene_id in new: cur.execute('INSERT INTO gene_set_member(set_id,gene_id) VALUES (%s,%s)',(set_id,gene_id))
        if new:
            cur.execute('UPDATE gene_set SET version=version+1 WHERE id=%s RETURNING version',(set_id,)); version=cur.fetchone()['version']
            record_history(cur,user_id,set_id,'add_members',version,{'gene_ids':new})
    return jsonify(added=len(new),already_present=len(ids)-len(new),version=version)

@bp.delete('/<int:set_id>/members/<int:gene_id>')
@protected(write=True)
def remove_member(user_id,set_id,gene_id):
    version=expected_version(json_object())
    with db() as conn,conn.cursor() as cur:
        target=locked_set(cur,set_id,user_id)
        if not target: return jsonify(error='Set not found'),404
        if target['version']!=version: return jsonify(error='Set changed; refresh and retry',version=target['version']),409
        cur.execute('DELETE FROM gene_set_member WHERE set_id=%s AND gene_id=%s RETURNING gene_id',(set_id,gene_id))
        if not cur.fetchone(): return jsonify(error='Member not found'),404
        cur.execute('UPDATE gene_set SET version=version+1 WHERE id=%s RETURNING version',(set_id,)); version=cur.fetchone()['version']
        record_history(cur,user_id,set_id,'remove_member',version,{'gene_id':gene_id})
    return jsonify(removed=gene_id,version=version)

@bp.get('/<int:set_id>/comparison')
@protected()
def compare(user_id,set_id):
    raw=request.args.get('other','')
    if not raw.isascii() or not raw.isdigit() or len(raw)>18 or int(raw)<1: raise ValueError('other must be a positive set ID')
    other=int(raw)
    with db() as conn,conn.cursor() as cur:
        # Deterministic lock order prevents concurrent comparisons and updates from deadlocking.
        cur.execute('SELECT id,name,version FROM gene_set WHERE owner_id=%s AND id=ANY(%s) ORDER BY id FOR SHARE',(user_id,[set_id,other])); sets={r['id']:r for r in cur.fetchall()}
        if set_id not in sets or other not in sets: return jsonify(error='Set not found'),404
        cur.execute('''SELECT g.id,g.namespace,g.external_id,g.symbol,
            bool_or(m.set_id=%s) AS in_left, bool_or(m.set_id=%s) AS in_right
            FROM gene_set_member m JOIN gene g ON g.id=m.gene_id WHERE m.set_id=ANY(%s)
            GROUP BY g.id ORDER BY g.namespace,g.external_id,g.id''',(set_id,other,[set_id,other]))
        rows=cur.fetchall()
    intersection=[]; union=[]; left_only=[]; right_only=[]
    for row in rows:
        left=row.pop('in_left'); right=row.pop('in_right'); union.append(row)
        if left and right: intersection.append(row)
        elif left: left_only.append(row)
        else: right_only.append(row)
    return jsonify(left=sets[set_id],right=sets[other],intersection=intersection,union=union,left_only=left_only,right_only=right_only)
