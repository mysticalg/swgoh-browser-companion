"""Trace selected native effect counters to character abilities, offline.

Run from the repository root. Default is a provenance audit only; --write
updates the small runtime owner catalogue. No account or network access.
"""
import argparse
parser=argparse.ArgumentParser();parser.add_argument('--write',action='store_true');args=parser.parse_args()
import gzip,json,collections,sys
from pathlib import Path
sys.path.insert(0,'helper');import questcombat as q
with gzip.open('helper/ability-catalogue.json.gz','rt',encoding='utf-8') as f:d=json.load(f)
wanted=['featcounter_outmaneuver_buff','demoralized_debuff','resilient_defense_buff_part1']
reverse=collections.defaultdict(list)
for key,row in d['effect'].items():
 for ref in row.get('effectReference',[]):reverse[ref.get('id')].append(key)
result={}
for tag in wanted:
 paths={key:[key] for key,row in d['effect'].items() if any(t.get('tag')==tag and not t.get('exclude') for t in row.get('descriptiveTag',[]))}
 todo=collections.deque(paths)
 while todo:
  child=todo.popleft()
  for parent in reverse.get(child,[]):
   if parent not in paths:paths[parent]=[parent]+paths[child];todo.append(parent)
 owners=[];seen=set()
 for rows in q.DATA['abilities'].values():
  for row in rows:
   pair=(row['unit'],row['ability'])
   if pair in seen or q.ROSTER_UNITS.get(row['unit'],{}).get('type')==2:continue
   seen.add(pair);a=d['ability'].get(row['ability'],{});roots=list(a.get('effectReference',[]))
   for tier in a.get('tier',[]):roots+=tier.get('effectReference',[])
   match=next((r['id'] for r in roots if r.get('id') in paths),None)
   if match:owners.append(dict(unit=row['unit'],ability=row['ability'],skill=row.get('skill'),path=paths[match]))
 result[tag]=owners
print({tag:[(r['unit'],r['ability'],len(r['path'])) for r in owners] for tag,owners in result.items()})
Path('work/quest-effect-owner-paths-20261212.json').write_text(json.dumps(dict(source=d['sources'],version=d['version'],effects=result),indent=2),encoding='utf-8')

if args.write:
 target=Path('helper/questcombat-effect-abilities.json.gz')
 with gzip.open(target,'rt',encoding='utf-8') as stream:catalogue=json.load(stream)
 for tag,owners in result.items():
  if not owners:raise RuntimeError('No proven character owner for '+tag)
  catalogue[tag]=[dict(unit=row['unit'],ability=row['ability'],kind=row['ability'].split('ability',1)[0]) for row in owners]
 with target.open('wb') as raw:
  with gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0) as stream:stream.write(json.dumps(catalogue,separators=(',',':'),sort_keys=True).encode())
