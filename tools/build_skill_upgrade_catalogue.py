"""Compile public skill recipes separately from the large combat graphs."""
import argparse,gzip,hashlib,json
from pathlib import Path

p=argparse.ArgumentParser();p.add_argument('source',type=Path);a=p.parse_args()
data={};hashes={};versions=set()
for name in ('recipe','skill','units','ability'):
 raw=(a.source/(name+'.json')).read_bytes();table=json.loads(raw)
 versions.add(table['version']);hashes[name]=hashlib.sha256(raw).hexdigest();data[name]=table['data']
if len(versions)!=1:raise SystemExit('Source versions disagree')
skills={s['id']:s for s in data['skill']}
recipe_ids={t['recipeId'] for s in skills.values() for t in s.get('tier',[])}
abilities={s['abilityReference'] for s in skills.values()}
result=dict(version=versions.pop(),sources=dict(repository='https://github.com/swgoh-utils/gamedata',sha256=hashes),
 recipes={r['id']:r for r in data['recipe'] if r['id'] in recipe_ids},skills=skills,
 abilities={r['id']:dict(nameKey=r['nameKey']) for r in data['ability'] if r['id'] in abilities},
 units={r['id']:dict(categories=r['categoryId'],type=r['combatType'],skills=r.get('skillReference',[]),abilities=[ref for key in ('basicAttackRef','limitBreakRef') for ref in (r.get(key) if isinstance(r.get(key),list) else [r[key]] if r.get(key) else [])]) for r in data['units']})
out=Path(__file__).resolve().parents[1]/'helper/skill-upgrade-catalogue.json.gz'
out.write_bytes(gzip.compress(json.dumps(result,separators=(',',':')).encode(),mtime=0))
print(json.dumps(dict(version=result['version'],skills=len(skills),recipes=len(result['recipes']),bytes=out.stat().st_size)))
