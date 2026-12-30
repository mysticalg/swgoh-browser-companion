"""Compare current supported boss inputs; reuse only an exact independently proved shared source."""
import argparse,gzip,hashlib,json,sys
from pathlib import Path
from copy import deepcopy
from native_game_data import Native
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode,text
import coliseum_data_qualification as qualification
import gac_buff_criteria

def build(cache,protos,boss):
 base=qualification._boss_proof(boss)
 shared=qualification._load('coliseum-pirateatst-qualification.json.gz')
 if shared['baseProofSha256']!=qualification._digest(qualification._load('coliseum-combat-qualification.json.gz')):raise ValueError('Shared proof belongs to another base')
 if not all(v is True for k,v in shared['sharedSourceQualification'].items() if k!='sourceSha256'):raise ValueError('Shared source comparison is incomplete')
 wire={};sources=[]
 for segment,proof in shared['segments'].items():
  for source in proof['sources']:
   raw=(cache/source['file']).read_bytes()
   if len(raw)!=source['length'] or hashlib.sha256(raw).hexdigest()!=source['sha256']:raise ValueError('Current source differs from independently qualified shared inputs')
   wire.update(decode(raw));sources.append(source)
 native=Native(protos);data=gac_buff_criteria.data();overrides={};comparisons={}
 for kind,tag,typ in [('ability',20,'Ability'),('effect',21,'Effect'),('skill',14,'SkillDefinition')]:
  rows={text(decode(r),1):r for r in wire[tag]};compared=[]
  for identity in base['compiledChecks'][kind]:
   current=native.message(typ,rows[identity]);pinned=data[kind][identity]
   if kind=='ability':
    current_norm,_=qualification._ability(identity,current,base);pinned_norm,_=qualification._ability(identity,pinned,base)
   else:current_norm,pinned_norm=current,pinned
   if current_norm!=pinned_norm:
    without_tags=lambda r:{k:v for k,v in r.items() if k!='descriptiveTag'}
    added={t['tag'] for t in current.get('descriptiveTag',[]) if not t.get('exclude')}-{t['tag'] for t in pinned.get('descriptiveTag',[]) if not t.get('exclude')}
    if kind!='effect' or without_tags(current)!=without_tags(pinned) or not added or any(not t.startswith('featcounter_') for t in added):
     changed=[k for k in set(current)|set(pinned) if current.get(k)!=pinned.get(k)]
     raise ValueError(f'Unqualified native {kind} change: {identity}: {changed}')
    overrides[identity]=dict(compiledSha256=qualification._digest(pinned),currentSha256=qualification._digest(current),currentDefinition=current)
   compared.append(identity)
  comparisons[kind]=compared
 campaign=next(native.message('Campaign',r) for r in wire[4001] if text(decode(r),1)=='ERA')
 missions={}
 def visit(value):
  if not isinstance(value,dict):return
  if value.get('id')==boss:
   for m in value['campaignNodeMission']:
    if m['id'] not in base['missionInputs']:continue
    projected=dict(id=m['id'],autoBattleEnabled=m['autoBattleEnabled'],battleDurationLimit=int(m['battleDurationLimit']),dailyBattleCapKey=m['dailyBattleCapKey'],maxPointsPerAttempt=m['maxPointsPerAttempt'],coliseumPointSource=m['coliseumPointSource'],grantedAbilities=m['grantedAbilities'],entryCostRequirementCount=len(m['entryCostRequirement']),conditionalEntryCostOverridePresent=m['conditionalEntryCostOverride'] is not None,entryCategoryAllowed=m['entryCategoryAllowed'],encounters=[dict(encounterId=e['encounterId'],allowChanceMechanics=e['allowChanceMechanics'],maxDeployedSquadSize=e['maxDeployedSquadSize'],encounterDurationLimit=int(e['encounterDurationLimit'])) for e in m['campaignNodeEncounter']])
    if projected!=base['missionInputs'][m['id']]:raise ValueError('Current mission differs from qualified Dryax settings: '+m['id'])
    missions[m['id']]=projected
  for v in value.values():
   for child in v if isinstance(v,list) else [v]:
    if isinstance(child,dict):visit(child)
 visit(campaign)
 if set(missions)!=set(base['missionInputs']):raise ValueError('Current Dryax missions are incomplete')
 caps={text(decode(r),1):r for r in wire[56]}
 for identity,expected in base['dailyActionCaps'].items():
  if native.message('DailyActionCap',caps[identity])!=expected:raise ValueError('Native free cap changed: '+identity)
 result=dict(schema=1,boss=boss,baseProofSha256=qualification._digest(base),compiledVersion=base['compiledVersion'],metadataVersion=shared['metadataVersion'],sharedProofSha256=qualification._digest(shared),sharedSourceQualification=shared['sharedSourceQualification'],segments=shared['segments'],targetingChecks=shared['targetingChecks'],targetingSources=shared['targetingSources'],deltaTables=shared['deltaTables'],missionInputs=missions,dailyActionCaps=base['dailyActionCaps'],requiredPolicyAbilityIds=base['requiredPolicyAbilityIds'],compiledChecks=deepcopy(base['compiledChecks']),effectOverrides=overrides,comparisons=comparisons)
 for identity,row in overrides.items():result['compiledChecks']['effect'][identity]=row['currentSha256']
 result['overchargeCatalogueSha256']=shared['overchargeCatalogueSha256']
 return result

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('cache',type=Path);parser.add_argument('protos',type=Path);parser.add_argument('--boss',choices=['DRYAX','TERENTATEK'],required=True);args=parser.parse_args()
 result=build(args.cache,args.protos,args.boss);out=Path(__file__).resolve().parents[1]/'helper'/('coliseum-'+args.boss.lower()+'-current-qualification.json.gz');out.write_bytes(gzip.compress(json.dumps(result,separators=(',',':')).encode(),mtime=0))
 print(json.dumps(dict(metadata=result['metadataVersion'],compared={k:len(v) for k,v in result['comparisons'].items()},effectOverrides=list(result['effectOverrides']),missions=list(result['missionInputs']))))
