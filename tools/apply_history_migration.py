"""Apply additive history and failed-import audit migrations to an existing Compose database."""
import argparse
import subprocess
from pathlib import Path

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--compose',default='compose.deploy.yaml',choices=['compose.yaml','compose.deploy.yaml'])
parser.add_argument('--project',help='Optional Compose project name')
args=parser.parse_args()
cmd=['docker','compose']
if args.project: cmd.extend(['-p',args.project])
cmd+=['-f',args.compose,'exec','-T','db','psql','-U','bio3514_admin','-d','bio3514','-v','ON_ERROR_STOP=1']
for table,script in [('gene_set_history','003_set_history.sql'),('import_failure','004_import_failure.sql')]:
    check=subprocess.run(cmd+['-Atc',f"SELECT to_regclass('public.{table}') IS NOT NULL"],cwd=root,check=True,stdout=subprocess.PIPE,text=True)
    if check.stdout.strip()=='f':
        with (root/'database'/script).open('rb') as source:
            subprocess.run(cmd,cwd=root,check=True,stdin=source)
    elif check.stdout.strip()!='t':
        raise SystemExit('Unable to determine whether the migration table exists: '+table)
subprocess.run(cmd+['-c','GRANT SELECT, INSERT ON gene_set_history TO bio3514_sets; GRANT USAGE, SELECT ON SEQUENCE gene_set_history_id_seq TO bio3514_sets; GRANT SELECT ON import_failure TO bio3514_sets;'],cwd=root,check=True)
print('Collection history and failed-import audit migrations are in place.')
