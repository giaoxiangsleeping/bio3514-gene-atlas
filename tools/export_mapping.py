"""Derive the accepted GeneID-UniProt mapping table from the audited bundled snapshot."""
import csv
import gzip
import json
from pathlib import Path

root=Path(__file__).resolve().parents[1]
with gzip.open(root/'data/snapshot_audited.json.gz','rt',encoding='utf-8') as stream:
    data=json.load(stream)
with (root/'data/identifier_mapping.tsv').open('w',encoding='utf-8',newline='') as out:
    writer=csv.writer(out,delimiter='\t',lineterminator='\n')
    writer.writerow(['gene_namespace','gene_external_id','gene_symbol','protein_namespace','protein_accession','source_snapshot'])
    for entry in data['entries']:
        ids=[x['id'] for x in entry.get('uniProtKBCrossReferences',[]) if x.get('database')=='GeneID']
        genes=entry.get('genes',[])
        if len(ids)!=1 or len(genes)!=1 or not genes[0].get('geneName',{}).get('value'):
            raise ValueError('Snapshot entry violates mapping selection rule')
        writer.writerow(['NCBI Gene',ids[0],genes[0]['geneName']['value'],'UniProtKB',entry['primaryAccession'],'snapshot_audited.json.gz'])
print('Exported',len(data['entries']),'mapping rows.')
