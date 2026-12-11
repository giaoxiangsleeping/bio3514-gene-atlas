"""Import the course snapshot atomically. DATABASE_URL must point to an initialized database."""
import gzip
import hashlib
import json
import os
import sys
import argparse
from datetime import datetime
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

SNAPSHOT = Path(__file__).resolve().parents[1] / 'data' / 'snapshot.json.gz'

def import_snapshot(connection, snapshot=SNAPSHOT):
    """Import atomically; after rollback, persist a failure record when the database is available."""
    snapshot = Path(snapshot)
    try:
        return _import_snapshot(connection, snapshot)
    except Exception as error:
        # This transaction is separate from the rolled-back import. If the DB itself is
        # unavailable, preserve the original error and report that audit logging failed.
        try:
            try:
                digest = hashlib.sha256(snapshot.read_bytes()).hexdigest()
            except OSError:
                digest = None
            reason = str(error) or type(error).__name__
            for path in (str(snapshot.resolve()), str(snapshot)):
                reason = reason.replace(path, snapshot.name or 'unknown')
            with connection.transaction():
                connection.execute('INSERT INTO import_failure(snapshot_name,sha256,error_type,reason) VALUES (%s,%s,%s,%s)',
                                   (snapshot.name or 'unknown',digest,type(error).__name__,reason[:1000]))
        except Exception:
            print('Import failure could not be recorded in the database.', file=sys.stderr)
        raise

def _import_snapshot(connection, snapshot=SNAPSHOT):
    digest = hashlib.sha256(snapshot.read_bytes()).hexdigest()
    with gzip.open(snapshot, 'rt', encoding='utf-8') as stream:
        data = json.load(stream)
    entries, annotations, terms = data['entries'], data['annotations'], data['terms']
    audit = data.get('mapping_audit')
    if audit is not None:
        if not isinstance(audit, dict) or audit.get('schema_version') != 1:
            raise ValueError('Unsupported mapping audit format')
        counts = [audit.get('candidates_returned'), audit.get('candidates_examined'), audit.get('candidates_unexamined')]
        unmapped = audit.get('unmapped')
        if any(type(v) is not int or v < 0 for v in counts) or not isinstance(unmapped,list) or not isinstance(audit.get('query_url'),str) or not audit['query_url']:
            raise ValueError('Invalid mapping audit counts or source query')
        if counts[0] != counts[1]+counts[2] or counts[1] != len(entries)+len(unmapped):
            raise ValueError('Mapping audit counts do not reconcile')
        if any(not isinstance(x,dict) or not isinstance(x.get('accession'),str) or not x['accession'] or not isinstance(x.get('reason'),str) or not x['reason'] or not isinstance(x.get('details'),dict) for x in unmapped):
            raise ValueError('Invalid unmapped record')
        rejected_ids=[x['accession'] for x in unmapped]
        if len(set(rejected_ids)) != len(rejected_ids) or set(rejected_ids) & {x['primaryAccession'] for x in entries}:
            raise ValueError('Duplicate or conflicting unmapped accessions')
    version = 'snapshot-sha256:' + digest
    with connection.transaction():
        with connection.cursor() as cur:
            # Serialize imports of this snapshot before checking batch identity.
            cur.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))', (digest,))
            for name, url in [('UniProt', 'https://www.uniprot.org/'), ('QuickGO', 'https://www.ebi.ac.uk/QuickGO/')]:
                cur.execute('INSERT INTO source(name,url) VALUES (%s,%s) ON CONFLICT (name) DO UPDATE SET name=EXCLUDED.name RETURNING id', (name,url))
                source_id = cur.fetchone()[0]
                cur.execute('SELECT id,status FROM import_batch WHERE source_id=%s AND sha256=%s', (source_id,digest))
                old = cur.fetchone()
                if old:
                    if old[1] != 'completed':
                        raise ValueError('Existing batch is not completed; inspect it before importing again')
                    if name == 'UniProt': uniprot_batch = old[0]
                    else: quickgo_batch = old[0]
                    continue
                cur.execute('INSERT INTO import_batch(source_id,retrieved_at,release,sha256,status) VALUES (%s,%s,%s,%s,%s) RETURNING id',
                            (source_id,data['retrieved_at'],data.get('uniprot_release') if name == 'UniProt' else None,digest,'running'))
                if name == 'UniProt': uniprot_batch = cur.fetchone()[0]
                else: quickgo_batch = cur.fetchone()[0]
            cur.execute('SELECT status FROM import_batch WHERE id IN (%s,%s) ORDER BY id', (uniprot_batch,quickgo_batch))
            statuses = [r[0] for r in cur.fetchall()]
            if statuses == ['completed','completed']:
                print('Snapshot already imported; no changes made.')
                return False
            if 'completed' in statuses:
                raise ValueError('Only part of this snapshot exists; inspect batches before retrying')
            if audit is not None:
                cur.execute('''UPDATE import_batch SET mapping_audit_status='complete', candidates_returned=%s,
                               candidates_examined=%s,candidates_unexamined=%s,mapping_query=%s WHERE id=%s''',
                            (counts[0],counts[1],counts[2],audit['query_url'],uniprot_batch))
                cur.execute("UPDATE import_batch SET mapping_audit_status='not_applicable' WHERE id=%s",(quickgo_batch,))
                for item in unmapped:
                    cur.execute('INSERT INTO import_unmapped(batch_id,accession,reason,details) VALUES (%s,%s,%s,%s)',
                                (uniprot_batch,item['accession'],item['reason'],Jsonb(item['details'])))
            cur.execute("INSERT INTO species VALUES (9606,'Homo sapiens') ON CONFLICT (taxon_id) DO NOTHING")
            for entry in entries:
                accession = entry['primaryAccession']
                ids = [x['id'] for x in entry.get('uniProtKBCrossReferences',[]) if x['database']=='GeneID']
                genes = entry.get('genes',[])
                if len(ids) != 1 or len(genes) != 1 or not genes[0].get('geneName'):
                    raise ValueError(f'Ambiguous or missing gene mapping: {accession}')
                gene = genes[0]
                symbol = gene['geneName']['value']
                cur.execute("INSERT INTO gene(namespace,external_id,species_id,symbol) VALUES ('NCBI Gene',%s,9606,%s) ON CONFLICT (namespace,external_id) DO NOTHING", (ids[0],symbol))
                cur.execute("SELECT id,species_id,symbol FROM gene WHERE namespace='NCBI Gene' AND external_id=%s", (ids[0],))
                gene_id, species_id, old_symbol = cur.fetchone()
                if species_id != 9606 or old_symbol != symbol:
                    raise ValueError(f'Existing gene conflicts with snapshot: {ids[0]}')
                aliases = {symbol} | {x['value'] for x in gene.get('synonyms',[]) if x.get('value')}
                for alias in aliases:
                    cur.execute('INSERT INTO gene_alias VALUES (%s,%s) ON CONFLICT DO NOTHING', (gene_id,alias))
                description = entry.get('proteinDescription',{})
                name = description.get('recommendedName',{}).get('fullName',{}).get('value')
                if not name:
                    name = description.get('submissionNames',[{}])[0].get('fullName',{}).get('value') if description.get('submissionNames') else None
                cur.execute('INSERT INTO protein(accession,species_id,name) VALUES (%s,9606,%s) ON CONFLICT (accession) DO NOTHING', (accession,name))
                cur.execute('SELECT species_id,name FROM protein WHERE accession=%s', (accession,))
                if cur.fetchone() != (9606,name):
                    raise ValueError(f'Existing protein conflicts with snapshot: {accession}')
                cur.execute('INSERT INTO gene_protein VALUES (%s,%s,%s)', (gene_id,accession,uniprot_batch))
            for go_id, term in terms.items():
                cur.execute('INSERT INTO go_term VALUES (%s) ON CONFLICT DO NOTHING', (go_id,))
                cur.execute('INSERT INTO go_term_version VALUES (%s,%s,%s,%s)', (go_id,version,term['name'],term['aspect']))
            for item in annotations:
                product = item['geneProductId']
                if not product.startswith('UniProtKB:'):
                    raise ValueError(f'Unexpected product namespace: {product}')
                qualifier = item['qualifier']
                date = datetime.strptime(item['date'],'%Y%m%d').date() if item.get('date') else None
                cur.execute('''INSERT INTO annotation(protein_accession,go_id,ontology_version,batch_id,external_id,qualifier,is_not,evidence_code,reference,assigned_by,annotation_date)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)''',
                    (product.split(':',1)[1],item['goId'],version,quickgo_batch,item['id'],qualifier,
                     'NOT' in qualifier.split('|'),item['goEvidence'],item['reference'],item['assignedBy'],date))
            for batch, count in [(uniprot_batch,len(entries)),(quickgo_batch,len(annotations))]:
                cur.execute("UPDATE import_batch SET status='completed', input_count=%s, inserted_count=%s WHERE id=%s", (count,count,batch))
    print(f'Imported {len(entries)} proteins and {len(annotations)} annotations; snapshot sha256={digest}')
    return True

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot',type=Path,default=SNAPSHOT)
    args=parser.parse_args()
    url = os.environ.get('DATABASE_URL')
    if not url: raise SystemExit('Set DATABASE_URL before running the importer.')
    with psycopg.connect(url) as conn:
        import_snapshot(conn,args.snapshot)
