"""Back up the Compose database or restore an archive into a NEW database in the same cluster."""
import argparse
import re
import subprocess
from pathlib import Path

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--compose',default='compose.deploy.yaml',choices=['compose.yaml','compose.deploy.yaml'])
parser.add_argument('--project',help='Optional Compose project name; defaults to the selected compose file.')
sub=parser.add_subparsers(dest='action',required=True)
b=sub.add_parser('backup'); b.add_argument('archive',type=Path)
r=sub.add_parser('restore'); r.add_argument('archive',type=Path); r.add_argument('database')
args=parser.parse_args()
cmd=['docker','compose']
if args.project: cmd.extend(['-p',args.project])
cmd.extend(['-f',args.compose,'exec','-T','db'])
if args.action=='backup':
    args.archive.parent.mkdir(parents=True,exist_ok=True)
    with args.archive.open('xb') as out:
        subprocess.run(cmd+['pg_dump','-U','bio3514_admin','-d','bio3514','-Fc'],stdout=out,check=True)
    print('Backup saved:',args.archive)
else:
    if not re.fullmatch(r'restore_[a-z0-9_]{1,45}',args.database):
        raise SystemExit('Restore database name must start with restore_ and contain only lowercase letters, digits and underscores.')
    if not args.archive.is_file(): raise SystemExit('Backup file does not exist.')
    subprocess.run(cmd+['createdb','-U','bio3514_admin',args.database],check=True)
    with args.archive.open('rb') as src:
        subprocess.run(cmd+['pg_restore','-U','bio3514_admin','-d',args.database,'--no-owner','--no-privileges'],stdin=src,check=True)
    print('Restored into new database:',args.database)
