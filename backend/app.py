"""Read-only API for the BIO3514 project; configuration is supplied via environment variables."""
import os
import re
import secrets
import psycopg
from psycopg.rows import dict_row
from flask import Flask, abort, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.exceptions import HTTPException

app = Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get('FLASK_SECRET_KEY'), SESSION_COOKIE_HTTPONLY=True,
                  SESSION_COOKIE_SAMESITE='Strict', SESSION_COOKIE_SECURE=False)
_DUMMY_HASH = generate_password_hash('not-a-real-password')

def connect():
    return psycopg.connect(host=os.environ.get('DB_HOST','127.0.0.1'), port=os.environ.get('POSTGRES_PORT','55432'), dbname='bio3514', user='bio3514_reader', password=os.environ['DB_READER_PASSWORD'], row_factory=dict_row)

def auth_connect():
    return psycopg.connect(host=os.environ.get('DB_HOST','127.0.0.1'), port=os.environ.get('POSTGRES_PORT','55432'), dbname='bio3514', user='bio3514_auth', password=os.environ['DB_AUTH_PASSWORD'], row_factory=dict_row)

def auth_configured():
    return bool(app.secret_key and os.environ.get('DB_AUTH_PASSWORD'))

@app.post('/api/v1/auth/login')
def login():
    if not auth_configured(): return jsonify(error='Authentication is not configured'), 503
    body = request.get_json(silent=True)
    if not isinstance(body, dict): return jsonify(error='Expected a JSON object'), 400
    username, password = body.get('username'), body.get('password')
    if not isinstance(username, str) or not isinstance(password, str) or not (1 <= len(username) <= 100 and 1 <= len(password) <= 256):
        return jsonify(error='Invalid credentials format'), 400
    with auth_connect() as conn, conn.cursor() as cur:
        cur.execute('SELECT id,username,password_hash,role FROM app_user WHERE username=%s', (username,))
        user = cur.fetchone()
    valid = check_password_hash(user['password_hash'] if user else _DUMMY_HASH, password)
    if not user or not valid: return jsonify(error='Invalid username or password'), 401
    session.clear()
    session.update(user_id=user['id'], username=user['username'], role=user['role'], csrf_token=secrets.token_urlsafe(32))
    return jsonify(username=user['username'], role=user['role'], csrf_token=session['csrf_token'])

@app.get('/api/v1/auth/session')
def current_session():
    if not auth_configured(): return jsonify(error='Authentication is not configured'), 503
    if 'user_id' not in session: return jsonify(error='Authentication required'), 401
    return jsonify(username=session['username'], role=session['role'], csrf_token=session['csrf_token'])

@app.post('/api/v1/auth/logout')
def logout():
    if not auth_configured(): return jsonify(error='Authentication is not configured'), 503
    if 'user_id' not in session: return jsonify(error='Authentication required'), 401
    token = request.headers.get('X-CSRF-Token', '')
    if not secrets.compare_digest(token, session.get('csrf_token', '')): return jsonify(error='Invalid CSRF token'), 403
    session.clear()
    return jsonify(message='Logged out')

def pagination():
    try:
        page = int(request.args.get('page','1'))
        size = int(request.args.get('page_size','20'))
    except ValueError:
        raise ValueError('page and page_size must be integers')
    if not 1 <= page <= 10000 or not 1 <= size <= 100:
        raise ValueError('page must be 1–10000 and page_size must be 1–100')
    return page, size

def go_filter():
    value=request.args.get('go','').strip()
    if value and not re.fullmatch(r'GO:\d{7}',value):
        raise ValueError('go must have format GO:0000000')
    return value

def selected_snapshot(cur):
    """Resolve a paired UniProt/QuickGO snapshot by QuickGO batch ID, or use the newest pair."""
    raw=request.args.get('snapshot','')
    if raw and (not raw.isascii() or not raw.isdigit() or len(raw)>18 or int(raw)<1):
        raise ValueError('snapshot must be a positive QuickGO batch ID')
    batch_id=int(raw) if raw else None
    cur.execute('''SELECT q.id AS quickgo_id,u.id AS uniprot_id,q.retrieved_at,q.sha256,u.release AS uniprot_release
                   FROM import_batch q JOIN source qs ON qs.id=q.source_id AND qs.name='QuickGO'
                   JOIN import_batch u ON u.sha256=q.sha256 AND u.status='completed'
                   JOIN source us ON us.id=u.source_id AND us.name='UniProt'
                   WHERE q.status='completed' AND (%s::bigint IS NULL OR q.id=%s)
                   ORDER BY q.retrieved_at DESC,q.id DESC LIMIT 1''',(batch_id,batch_id))
    result=cur.fetchone()
    if batch_id is not None and not result: abort(404,description='Snapshot not found or incomplete')
    return result

@app.get('/api/v1/snapshots')
def snapshots():
    with connect() as conn,conn.cursor() as cur:
        cur.execute('''SELECT q.id AS quickgo_id,u.id AS uniprot_id,q.retrieved_at,q.sha256,u.release AS uniprot_release
                       FROM import_batch q JOIN source qs ON qs.id=q.source_id AND qs.name='QuickGO'
                       JOIN import_batch u ON u.sha256=q.sha256 AND u.status='completed'
                       JOIN source us ON us.id=u.source_id AND us.name='UniProt'
                       WHERE q.status='completed' ORDER BY q.retrieved_at DESC,q.id DESC LIMIT 100''')
        items=cur.fetchall()
    return jsonify(items=items,limit=100)

@app.errorhandler(ValueError)
def bad_request(error): return jsonify(error=str(error)), 400

@app.errorhandler(HTTPException)
def http_error(error): return jsonify(error=error.description), error.code

@app.errorhandler(psycopg.Error)
def database_error(error):
    app.logger.exception('Database error')
    return jsonify(error='Database unavailable or query failed'), 503

@app.get('/api/v1/health')
def health():
    with connect() as conn, conn.cursor() as cur:
        cur.execute('SELECT 1')
        cur.fetchone()
    return jsonify(status='ok')

@app.get('/api/v1/statistics/annotations')
def annotation_statistics():
    species = request.args.get('species', '9606').strip()
    if not species.isascii() or not species.isdigit() or len(species) > 9 or int(species) < 1:
        raise ValueError('species must be a positive numeric taxonomy ID')
    with connect() as conn, conn.cursor() as cur:
        cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        snapshot = selected_snapshot(cur)
        batch = {'id':snapshot['quickgo_id'],'retrieved_at':snapshot['retrieved_at'],'sha256':snapshot['sha256']} if snapshot else None
        if not batch:
            return jsonify(species=int(species),batch=None,totals={'proteins':0,'annotations':0},aspects=[],evidence=[])
        params=(batch['id'],int(species))
        base = ''' FROM annotation a JOIN protein p ON p.accession=a.protein_accession
                   JOIN go_term_version t ON (t.go_id,t.ontology_version)=(a.go_id,a.ontology_version)
                   WHERE a.batch_id=%s AND p.species_id=%s AND NOT a.is_not'''
        cur.execute('SELECT count(DISTINCT a.protein_accession) AS proteins,count(*) AS annotations'+base,params)
        totals=cur.fetchone()
        cur.execute('SELECT t.aspect AS category,count(DISTINCT a.protein_accession) AS proteins,count(*) AS annotations'+base+' GROUP BY t.aspect ORDER BY t.aspect',params)
        aspects=cur.fetchall()
        cur.execute('SELECT a.evidence_code AS category,count(DISTINCT a.protein_accession) AS proteins,count(*) AS annotations'+base+' GROUP BY a.evidence_code ORDER BY annotations DESC,category',params)
        evidence=cur.fetchall()
    return jsonify(species=int(species),batch=batch,totals=totals,aspects=aspects,evidence=evidence)

@app.get('/api/v1/import-batches')
def import_batches():
    page,size=pagination()
    with connect() as conn, conn.cursor() as cur:
        cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        cur.execute('SELECT count(*) AS total FROM import_batch')
        total=cur.fetchone()['total']
        cur.execute('''SELECT b.id,b.retrieved_at,b.release,b.sha256,b.status,b.input_count,b.inserted_count,
                       b.duplicate_count,b.rejected_count,b.updated_count,s.name AS source_name,s.url AS source_url
                       FROM import_batch b JOIN source s ON s.id=b.source_id
                       ORDER BY b.retrieved_at DESC,b.id DESC LIMIT %s OFFSET %s''',(size,(page-1)*size))
        items=cur.fetchall()
    return jsonify(items=items,page=page,page_size=size,total=total)

@app.get('/api/v1/import-batches/<int:batch_id>')
def import_batch_detail(batch_id):
    page,size=pagination()
    try:
        unmapped_page=int(request.args.get('unmapped_page','1'))
    except ValueError:
        raise ValueError('unmapped_page must be an integer')
    if not 1 <= unmapped_page <= 10000:
        raise ValueError('unmapped_page must be 1–10000')
    with connect() as conn, conn.cursor() as cur:
        cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        cur.execute('''SELECT b.id,b.retrieved_at,b.release,b.sha256,b.status,b.input_count,b.inserted_count,
                       b.duplicate_count,b.rejected_count,b.updated_count,b.mapping_audit_status,b.candidates_returned,
                       b.candidates_examined,b.candidates_unexamined,b.mapping_query,s.name AS source_name,s.url AS source_url
                       FROM import_batch b JOIN source s ON s.id=b.source_id WHERE b.id=%s''',(batch_id,))
        batch=cur.fetchone()
        if not batch: return jsonify(error='Import batch not found'),404
        cur.execute('SELECT count(*) AS total FROM import_rejection WHERE batch_id=%s',(batch_id,))
        total=cur.fetchone()['total']
        cur.execute('''SELECT id,source_identifier,reason FROM import_rejection WHERE batch_id=%s
                       ORDER BY id LIMIT %s OFFSET %s''',(batch_id,size,(page-1)*size))
        records=cur.fetchall()
        unmapped_total=None
        unmapped_items=[]
        if batch['mapping_audit_status'] == 'complete':
            cur.execute('SELECT count(*) AS total FROM import_unmapped WHERE batch_id=%s',(batch_id,))
            unmapped_total=cur.fetchone()['total']
            cur.execute('''SELECT id,accession,reason,details FROM import_unmapped WHERE batch_id=%s
                           ORDER BY id LIMIT %s OFFSET %s''',(batch_id,size,(unmapped_page-1)*size))
            unmapped_items=cur.fetchall()
    return jsonify(batch=batch,rejections={'items':records,'page':page,'page_size':size,'total':total},
                   unmapped={'status':batch['mapping_audit_status'],'items':unmapped_items,'page':unmapped_page,
                             'page_size':size,'total':unmapped_total})

@app.get('/api/v1/genes')
def genes():
    page,size=pagination()
    query=request.args.get('q','').strip()
    if len(query)>100: raise ValueError('q must be at most 100 characters')
    go=go_filter()
    species=request.args.get('species','').strip()
    if species and (not species.isascii() or not species.isdigit() or len(species)>9): raise ValueError('species must be a numeric taxonomy ID')
    # Parameterized ILIKE escapes user wildcard characters to make input literal.
    pattern='%' + query.replace('\\','\\\\').replace('%','\\%').replace('_','\\_') + '%'
    where="""EXISTS (SELECT 1 FROM gene_protein gp WHERE gp.gene_id=g.id AND gp.batch_id=%(uniprot_id)s)
        AND (%(query)s = '' OR g.external_id ILIKE %(pattern)s OR g.symbol ILIKE %(pattern)s
        OR EXISTS (SELECT 1 FROM gene_alias ga WHERE ga.gene_id=g.id AND ga.alias ILIKE %(pattern)s)
        OR EXISTS (SELECT 1 FROM gene_protein gp WHERE gp.gene_id=g.id AND gp.batch_id=%(uniprot_id)s AND gp.protein_accession ILIKE %(pattern)s))
        AND (%(species)s = '' OR g.species_id::text = %(species)s)
        AND (%(go)s = '' OR EXISTS (SELECT 1 FROM gene_protein gp JOIN annotation a ON a.protein_accession=gp.protein_accession WHERE gp.gene_id=g.id AND gp.batch_id=%(uniprot_id)s AND a.batch_id=%(quickgo_id)s AND a.go_id=%(go)s AND NOT a.is_not))"""
    params={'query':query,'pattern':pattern,'species':species,'go':go,'limit':size,'offset':(page-1)*size}
    with connect() as conn, conn.cursor() as cur:
        cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        snapshot=selected_snapshot(cur)
        if not snapshot: return jsonify(items=[],page=page,page_size=size,total=0,snapshot=None)
        params.update(uniprot_id=snapshot['uniprot_id'],quickgo_id=snapshot['quickgo_id'])
        cur.execute('SELECT count(*) AS total FROM gene g WHERE '+where,params); total=cur.fetchone()['total']
        cur.execute('SELECT g.id,g.namespace,g.external_id,g.symbol,g.species_id FROM gene g WHERE '+where+' ORDER BY g.namespace,g.external_id,g.id LIMIT %(limit)s OFFSET %(offset)s',params)
        rows=cur.fetchall()
    return jsonify(items=rows,page=page,page_size=size,total=total,snapshot=snapshot)

@app.get('/api/v1/genes/<int:gene_id>')
def gene_detail(gene_id):
    with connect() as conn, conn.cursor() as cur:
        cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        snapshot=selected_snapshot(cur)
        if not snapshot: return jsonify(error='Gene not found'),404
        cur.execute('''SELECT g.id,g.namespace,g.external_id,g.symbol,g.species_id FROM gene g WHERE g.id=%s
                       AND EXISTS (SELECT 1 FROM gene_protein gp WHERE gp.gene_id=g.id AND gp.batch_id=%s)''',(gene_id,snapshot['uniprot_id'])); gene=cur.fetchone()
        if gene is None: return jsonify(error='Gene not found'),404
        cur.execute('SELECT alias FROM gene_alias WHERE gene_id=%s ORDER BY alias',(gene_id,)); gene['aliases']=[x['alias'] for x in cur.fetchall()]
        cur.execute('SELECT DISTINCT p.accession,p.name FROM gene_protein gp JOIN protein p ON p.accession=gp.protein_accession WHERE gp.gene_id=%s AND gp.batch_id=%s ORDER BY p.accession',(gene_id,snapshot['uniprot_id'])); gene['proteins']=cur.fetchall()
        gene['snapshot']=snapshot
    return jsonify(gene)

@app.get('/api/v1/proteins')
def proteins_matching_go():
    page,size=pagination()
    terms=[part.strip() for part in request.args.get('go_all','').split(',')]
    if len(terms)!=2 or any(not re.fullmatch(r'GO:[0-9]{7}',term) for term in terms) or terms[0]==terms[1]:
        raise ValueError('go_all must contain exactly two distinct GO identifiers, e.g. GO:0005515,GO:0005634')
    species=request.args.get('species','9606').strip()
    if not species.isascii() or not species.isdigit() or len(species)>9 or int(species)<1:
        raise ValueError('species must be a positive numeric taxonomy ID')
    with connect() as conn,conn.cursor() as cur:
        cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        snapshot=selected_snapshot(cur)
        if not snapshot: return jsonify(items=[],page=page,page_size=size,total=0,snapshot=None,go_all=terms)
        params={'quickgo':snapshot['quickgo_id'],'uniprot':snapshot['uniprot_id'],
                'species':int(species),'terms':terms,'limit':size,'offset':(page-1)*size}
        where=''' FROM protein p WHERE p.species_id=%(species)s
          AND EXISTS (SELECT 1 FROM gene_protein gp WHERE gp.protein_accession=p.accession AND gp.batch_id=%(uniprot)s)
          AND EXISTS (SELECT 1 FROM annotation a WHERE a.protein_accession=p.accession AND a.batch_id=%(quickgo)s
                      AND NOT a.is_not AND a.go_id=ANY(%(terms)s)
                      GROUP BY a.protein_accession HAVING count(DISTINCT a.go_id)=2)'''
        cur.execute('SELECT count(*) AS total'+where,params); total=cur.fetchone()['total']
        cur.execute('SELECT p.accession,p.name,p.species_id'+where+' ORDER BY p.accession LIMIT %(limit)s OFFSET %(offset)s',params)
        items=cur.fetchall()
        accessions=[item['accession'] for item in items]
        if accessions:
            cur.execute('''SELECT gp.protein_accession,g.id,g.namespace,g.external_id,g.symbol
                           FROM gene_protein gp JOIN gene g ON g.id=gp.gene_id
                           WHERE gp.batch_id=%s AND gp.protein_accession=ANY(%s)
                           ORDER BY gp.protein_accession,g.namespace,g.external_id,g.id''',
                        (snapshot['uniprot_id'],accessions))
            genes_by_protein={accession:[] for accession in accessions}
            for row in cur.fetchall():
                accession=row.pop('protein_accession')
                genes_by_protein[accession].append(row)
            for item in items: item['genes']=genes_by_protein[item['accession']]
    return jsonify(items=items,page=page,page_size=size,total=total,snapshot=snapshot,go_all=terms)

@app.get('/api/v1/proteins/<accession>/annotations')
def protein_annotations(accession):
    if len(accession)>32: raise ValueError('accession is too long')
    page,size=pagination()
    with connect() as conn, conn.cursor() as cur:
        cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        snapshot=selected_snapshot(cur)
        if not snapshot: return jsonify(error='Protein not found'),404
        cur.execute('''SELECT p.accession,p.name,p.species_id FROM protein p WHERE p.accession=%s
                       AND EXISTS (SELECT 1 FROM gene_protein gp WHERE gp.protein_accession=p.accession AND gp.batch_id=%s)''',(accession,snapshot['uniprot_id'])); protein=cur.fetchone()
        if not protein: return jsonify(error='Protein not found'),404
        cur.execute('SELECT count(*) AS total FROM annotation WHERE protein_accession=%s AND batch_id=%s',(accession,snapshot['quickgo_id'])); total=cur.fetchone()['total']
        cur.execute('''SELECT a.external_id,a.go_id,t.name AS go_name,t.aspect,a.qualifier,a.is_not,a.evidence_code,a.reference,a.assigned_by,a.annotation_date,a.ontology_version
          FROM annotation a JOIN go_term_version t ON (t.go_id,t.ontology_version)=(a.go_id,a.ontology_version)
          WHERE a.protein_accession=%s AND a.batch_id=%s ORDER BY a.go_id,a.external_id LIMIT %s OFFSET %s''',(accession,snapshot['quickgo_id'],size,(page-1)*size)); rows=cur.fetchall()
    return jsonify(protein=protein,items=rows,page=page,page_size=size,total=total,snapshot=snapshot)

from sets import bp as sets_blueprint, protected as maintainer_only, db as sets_connect
app.extensions['auth_connect'] = auth_connect
app.register_blueprint(sets_blueprint)

@app.get('/api/v1/import-failures')
@maintainer_only()
def import_failures(user_id):
    page,size=pagination()
    with sets_connect() as conn, conn.cursor() as cur:
        cur.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
        cur.execute('SELECT count(*) AS total FROM import_failure')
        total=cur.fetchone()['total']
        cur.execute('SELECT id,snapshot_name,sha256,error_type,reason,occurred_at FROM import_failure ORDER BY id DESC LIMIT %s OFFSET %s',(size,(page-1)*size))
        items=cur.fetchall()
    return jsonify(items=items,page=page,page_size=size,total=total)

if __name__ == '__main__':
    app.run(host='127.0.0.1',port=5000,debug=False)
