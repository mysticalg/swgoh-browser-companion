"""Compile version-matched public target sets/rules; never account data."""
import argparse, gzip, hashlib, json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument('source', type=Path)
args = parser.parse_args()
tables = {}; hashes = {}; versions = set()
for name in ('targetingSet', 'battleTargetingRule'):
    raw = (args.source / (name + '.json')).read_bytes()
    source = json.loads(raw); versions.add(source['version'])
    hashes[name] = hashlib.sha256(raw).hexdigest()
    rows = source['data']
    if any(not row.get('id') for row in rows) or len({row['id'] for row in rows}) != len(rows):
        raise SystemExit('Ambiguous native targeting identifiers')
    tables[name] = {row['id']: row for row in rows}
if len(versions) != 1:
    raise SystemExit('Native targeting source versions disagree')
data = dict(version=versions.pop(), sources=dict(repository='https://github.com/swgoh-utils/gamedata', sha256=hashes), **tables)
target = Path(__file__).resolve().parents[1] / 'helper/targeting-catalogue.json.gz'
target.write_bytes(gzip.compress(json.dumps(data, separators=(',', ':')).encode(), mtime=0))
print(json.dumps(dict(version=data['version'], counts={key: len(value) for key, value in tables.items()}, bytes=target.stat().st_size)))
