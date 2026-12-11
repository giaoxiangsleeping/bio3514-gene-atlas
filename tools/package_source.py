"""Create a source archive from Git-tracked and non-ignored project files, without Git metadata."""
import argparse
import subprocess
import zipfile
from pathlib import Path

root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('output',type=Path,help='New ZIP path; an existing file is never overwritten')
args=parser.parse_args()
raw=subprocess.run(['git','ls-files','--cached','--others','--exclude-standard','-z'],
                   cwd=root,check=True,stdout=subprocess.PIPE).stdout
paths=sorted(set(x.decode('utf-8') for x in raw.split(b'\0') if x))
for name in paths:
    path=Path(name)
    if path.is_absolute() or '..' in path.parts or path.parts[0] in {'.git','.venv','.backups'} or name=='.env':
        raise SystemExit('Unsafe archive entry: '+name)
    if (root/path).is_symlink(): raise SystemExit('Symlink requires manual review: '+name)
if not {'README.md','data/snapshot.json.gz','data/snapshot_audited.json.gz'}<=set(paths):
    raise SystemExit('Required source or snapshots are missing.')
args.output.parent.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(args.output,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
    for name in paths:
        if (root/name).is_file(): archive.write(root/name,'bio3514-app/'+name)
print('Archive created:',args.output,'files:',len(paths))
