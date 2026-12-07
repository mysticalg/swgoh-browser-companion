"""Compile public, version-matched ability/effect/skill tables; no account data."""
import argparse,gzip,hashlib,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('source',type=Path);a=p.parse_args();rows={};hashes={};versions=set()
for name in ('ability','effect','skill','units'):
 raw=(a.source/(name+'.json')).read_bytes();d=json.loads(raw);versions.add(d['version']);hashes[name]=hashlib.sha256(raw).hexdigest()
 if name=='units':
  if any(type(r.get('squadPositionPriority'))!=int or not -(1<<31)<=r['squadPositionPriority']<1<<31 for r in d['data']):raise SystemExit('Native unit squad position priorities are absent or invalid')
  rows['unit']={r['id']:dict(categories=r['categoryId'],squadPositionPriority=r['squadPositionPriority'],actionCountMin=r.get('actionCountMin',0),actionCountMax=r.get('actionCountMax',0),combatType=r.get('combatType',1),abilityReferences=[dict(id=ref['abilityId'],kind=kind,requiredSkillTier=ref['requiredSkillTier']) for key,kind in (('basicAttackRef','basic'),('leaderAbilityRef','leader'),('limitBreakRef','special'),('uniqueAbilityRef','unique')) for ref in (r.get(key) if isinstance(r.get(key),list) else [r[key]] if r.get(key) else [])]) for r in d['data']}
 else:rows[name]={r['id']:r for r in d['data']}
if len(versions)!=1:raise SystemExit('Source versions disagree')
result=dict(version=versions.pop(),sources=dict(repository='https://github.com/swgoh-utils/gamedata',sha256=hashes),**rows)
out=Path(__file__).resolve().parents[1]/'helper/ability-catalogue.json.gz';out.write_bytes(gzip.compress(json.dumps(result,separators=(',',':')).encode(),mtime=0))
print(json.dumps(dict(version=result['version'],counts={k:len(v) for k,v in rows.items()},bytes=out.stat().st_size)))
