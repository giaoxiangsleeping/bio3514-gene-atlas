"""Fetch a new audited snapshot; never overwrite an existing file."""
import argparse
import datetime
import gzip
import hashlib
import json
import time
from pathlib import Path
import requests

DATA_DIR=Path(__file__).resolve().parent
QUERY='(organism_id:9606) AND (reviewed:true) AND (database:GeneID)'
UNIPROT_URL='https://rest.uniprot.org/uniprotkb/search'
QUICKGO_URL='https://www.ebi.ac.uk/QuickGO/services/annotation/search'
s=requests.Session()
s.headers.update({'User-Agent':'BIO3514-course-project/1.0','Accept':'application/json'})

def get(url,params):
    for attempt in range(4):
        try:
            r=s.get(url,params=params,timeout=90);r.raise_for_status();return r
        except requests.RequestException:
            if attempt==3: raise
            time.sleep(2**attempt)

def select_candidates(candidates, limit=200):
    entries=[];unmapped=[];examined=0
    for item in candidates:
        if len(entries)>=limit: break
        examined+=1
        accession=item['primaryAccession']
        ids=[x['id'] for x in item.get('uniProtKBCrossReferences',[]) if x.get('database')=='GeneID']
        genes=item.get('genes',[])
        reasons=[]
        if len(ids)!=1: reasons.append('gene_id_count_not_one')
        if len(genes)!=1: reasons.append('gene_entry_count_not_one')
        elif not genes[0].get('geneName',{}).get('value'): reasons.append('gene_symbol_missing')
        if reasons:
            unmapped.append({'accession':accession,'reason':';'.join(reasons),
                             'details':{'gene_ids':ids,'gene_entry_count':len(genes),'gene_symbols':[g.get('geneName',{}).get('value') for g in genes]}})
        else: entries.append(item)
    return entries,{'schema_version':1,'selection_scope':'first 500 returned UniProt records, inspected in accession order until 200 accepted',
                    'candidates_returned':len(candidates),'candidates_examined':examined,
                    'candidates_unexamined':len(candidates)-examined,'unmapped':unmapped}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=DATA_DIR/'snapshot_audited.json.gz')
    args=parser.parse_args()
    if args.output.exists(): raise SystemExit(f'Refusing to overwrite existing file: {args.output}')
    response=get(UNIPROT_URL,{'query':QUERY,'format':'json','size':500,'sort':'accession asc'})
    candidates=response.json()['results']
    entries,audit=select_candidates(candidates)
    if len(entries)<200: raise RuntimeError(f'Only {len(entries)} usable proteins returned')
    audit['query_url']=response.url
    annotations=[]
    for start in range(0,len(entries),20):
        ids=','.join('UniProtKB:'+e['primaryAccession'] for e in entries[start:start+20]);page=1
        while True:
            body=get(QUICKGO_URL,{'geneProductId':ids,'limit':100,'page':page}).json()
            annotations.extend(body['results'])
            if page>=body['pageInfo']['total']: break
            page+=1
        print(f'{min(start+20,len(entries))}/{len(entries)} proteins; {len(annotations)} annotations',flush=True)
    accessions={e['primaryAccession'] for e in entries}
    if any(x['geneProductId'] not in {'UniProtKB:'+a for a in accessions} for x in annotations):
        raise ValueError('QuickGO returned an unselected protein')
    if len({x['id'] for x in annotations})!=len(annotations): raise ValueError('Duplicate QuickGO annotation ID')
    ids=sorted({a['goId'] for a in annotations});terms={}
    for start in range(0,len(ids),100):
        body=get('https://www.ebi.ac.uk/QuickGO/services/ontology/go/terms/'+','.join(ids[start:start+100]),{}).json()
        for term in body.get('results',[]): terms[term['id']]={'name':term['name'],'aspect':term.get('aspect')}
    if set(ids)!=set(terms): raise ValueError('One or more GO terms could not be resolved')
    payload={'retrieved_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'uniprot_release':response.headers.get('x-uniprot-release'),
             'uniprot_query':response.url,'quickgo_query':'geneProductId=UniProtKB accessions',
             'mapping_audit':audit,'entries':entries,'annotations':annotations,'terms':terms}
    # Exclusive creation avoids replacing an older snapshot if this command is re-run.
    with args.output.open('xb') as output:
        with gzip.GzipFile(fileobj=output,mode='wb',mtime=0) as compressed:
            compressed.write(json.dumps(payload,ensure_ascii=False,separators=(',',':')).encode('utf-8'))
    print('Snapshot:',args.output,'SHA-256:',hashlib.sha256(args.output.read_bytes()).hexdigest())
    print(f"Examined {audit['candidates_examined']} of {audit['candidates_returned']} returned records; {len(audit['unmapped'])} did not satisfy mapping rules; {audit['candidates_unexamined']} not examined.")

if __name__=='__main__': main()
