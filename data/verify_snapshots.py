"""Check the packaged snapshots against their recorded digests and expected structure."""
import gzip
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parent
expected = {'snapshot.json.gz', 'snapshot_audited.json.gz'}
rows = (root / 'SHA256SUMS').read_text(encoding='utf-8').splitlines()
records = {}
for row in rows:
    digest, name = row.split()
    if name not in expected or name in records:
        raise SystemExit(f'Unexpected or duplicated manifest entry: {name}')
    records[name] = digest
if set(records) != expected:
    raise SystemExit('Snapshot checksum manifest is incomplete')
for name, expected_digest in records.items():
    path = root / name
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected_digest:
        raise SystemExit(f'Checksum mismatch: {name}')
    with gzip.open(path, 'rt', encoding='utf-8') as stream:
        snapshot = json.load(stream)
    counts = tuple(len(snapshot[key]) for key in ('entries', 'annotations', 'terms'))
    if counts != (200, 768, 229):
        raise SystemExit(f'Unexpected snapshot counts: {name}: {counts}')
    print(f'{name}: SHA-256 OK; proteins={counts[0]}, annotations={counts[1]}, GO terms={counts[2]}')
