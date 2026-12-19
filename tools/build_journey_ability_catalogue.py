"""Compile public, version-matched ability/effect/skill tables; no account data."""
import argparse,gzip,hashlib,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('source',type=Path);a=p.parse_args();rows={};hashes={};versions=set()
def ability_reference(ref,kind):
 return dict(id=ref['abilityId'],kind=kind,requiredSkillTier=ref.get('requiredSkillTier',0),requiredTier=ref.get('requiredTier',1),requiredRarity=ref.get('requiredRarity',1),requiredRelicTier=ref.get('requiredRelicTier',1),unlockRecipeId=ref.get('unlockRecipeId',''),inheritMappingId=ref.get('inheritMappingId',''))
for name in ('ability','effect','skill','units'):
 raw=(a.source/(name+'.json')).read_bytes();d=json.loads(raw);versions.add(d['version']);hashes[name]=hashlib.sha256(raw).hexdigest()
 if name=='units':
  if any(type(r.get('squadPositionPriority'))!=int or not -(1<<31)<=r['squadPositionPriority']<1<<31 for r in d['data']):raise SystemExit('Native unit squad position priorities are absent or invalid')
  if any(type(r.get('forceAlignment')) is not int or r['forceAlignment'] not in (1,2,3) for r in d['data']):raise SystemExit('Native unit force alignments are absent or invalid')
  rows['unit']={r['id']:dict(forceAlignment=r['forceAlignment'],categories=r['categoryId'],squadPositionPriority=r['squadPositionPriority'],actionCountMin=r.get('actionCountMin',0),actionCountMax=r.get('actionCountMax',0),combatType=r.get('combatType',1),unitClass=r.get('unitClass',6),rarity=r.get('rarity',8),skillReferences=[dict(id=s['skillId'],requiredTier=s.get('requiredTier',1),requiredRarity=s.get('requiredRarity',8),requiredRelicTier=s.get('requiredRelicTier',1)) for s in r.get('skillReference',[])],abilityReferences=[ability_reference(ref,kind) for key,kind in (('basicAttackRef','basic'),('leaderAbilityRef','leader'),('limitBreakRef','special'),('uniqueAbilityRef','unique')) for ref in (r.get(key) if isinstance(r.get(key),list) else [r[key]] if r.get(key) else [])]) for r in d['data']}
 else:rows[name]={r['id']:r for r in d['data']}
if len(versions)!=1:raise SystemExit('Source versions disagree')
result=dict(version=versions.pop(),sources=dict(repository='https://github.com/swgoh-utils/gamedata',sha256=hashes),**rows)
out=Path(__file__).resolve().parents[1]/'helper/ability-catalogue.json.gz';out.write_bytes(gzip.compress(json.dumps(result,separators=(',',':')).encode(),mtime=0))
print(json.dumps(dict(version=result['version'],counts={k:len(v) for k,v in rows.items()},bytes=out.stat().st_size)))
