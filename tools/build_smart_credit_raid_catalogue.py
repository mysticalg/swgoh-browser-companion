"""Extract free credit rewards and legacy raid gates from plain local GameData."""
import argparse,gzip,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import decode,first,text,field
from native_game_data import Native

def build(cache,protos,out):
 native=Native(protos);paths=list(cache.glob('0.41.1*'));prefix=max(paths,key=lambda p:p.stat().st_mtime).name.rsplit('_',2)[0]
 sources={};raids={};configs={};campaigns=[];scoring={}
 score_effects={'hiddenability_legacy_raidboss_damage_point_conversion','hiddenability_legacy_raidboss_damage_point_conversion_handler','hiddenability_legacy_raidboss_damage_point_conversion_handler_nihilus','generic_query_RECENT_DAMAGE_VALUE_blackboard_self','generic_query_RECENT_DAMAGE_VALUE_blackboard_self_CE','generic_query_no_protection_self'}
 for path in cache.glob(prefix+'*'):
  raw=path.read_bytes();wire=decode(raw)
  if any(wire.get(t) for t in (27,26,4001)):sources[path.name]=hashlib.sha256(raw).hexdigest()
  for row in wire.get(27,[]):
   value=native.message('GuildRaid',row);raids[value['id']]=value
  for row in wire.get(26,[]):
   value=native.message('GuildRaidConfig',row);configs[value['id']]=value
  for row in wire.get(21,[]):
   if text(decode(row),1) in score_effects:
    value=native.message('Effect',row);scoring[value['id']]=value;sources[path.name]=hashlib.sha256(raw).hexdigest()
  campaigns.extend(wire.get(4001,[]))
 credit={};missions={};caps=set()
 for raw_campaign in campaigns:
  campaign=decode(raw_campaign);cid=text(campaign,1)
  for raw_map in campaign.get(6,[]):
   maprow=decode(raw_map)
   for raw_group in maprow.get(6,[]):
    group=decode(raw_group)
    for raw_node in group.get(2,[]):
     node=decode(raw_node)
     for raw_mission in node.get(4,[]):
      mission=decode(raw_mission);key=':'.join((cid,text(maprow,1),text(node,1),str(first(group,1)),text(mission,1)))
      if cid in ('C01L','C01D','C01H','SHIPS'):
       rewards=[native.message('BucketItem',r) for r in mission.get(8,[])]
       amount=sum(r['minQuantity'] for r in rewards if r['type']==3 and r['id']=='GRIND' and type(r.get('minQuantity')) is int and r['minQuantity']>0 and r['minQuantity']==r['maxQuantity'])
       if amount:credit[key]=amount
      raid=next((r for r in raids.values() if r['legacyRaid'] and r['campaignElementIdentifier']['campaignId']==cid and r['campaignElementIdentifier']['campaignMapId']==text(maprow,1) and r['campaignElementIdentifier']['campaignNodeId']==text(node,1)),None)
      if not raid:continue
      rules=[native.message('EntryCategoryAllowed',first(r,t,b'')) for r,t in ((campaign,11),(maprow,13),(group,6),(node,15),(mission,15))]
      capkeys=[text(r,t) for r,t in ((campaign,10),(maprow,12),(group,5),(node,14),(mission,22)) if text(r,t)]
      caps.update(capkeys)
      missions[key]=dict(raidId=raid['id'],nameKey=text(mission,2),rules=rules,cost=[native.message('BucketItem',r) for r in mission.get(14,[])],
       capKeys=capkeys,cooldowns=[text(node,16),text(mission,21)],raidConfigId=text(mission,32),combat=first(mission,6,1),
       supplied=bool(first(maprow,11)) or bool(mission.get(40)),requirementIds=[text(mission,t) for t in (45,58) if text(mission,t)],unlockRequirementId=text(mission,57),
       pointsStructure=native.message('RaidPointsStructure',first(mission,59,b'')),maxPointsPerAttempt=first(mission,62),
       encounters=[native.message('CampaignNodeEncounter',r) for r in mission.get(9,[])])
 if set(scoring)!=score_effects:raise ValueError('Current native legacy point effects are incomplete')
 result=dict(version=prefix[:6]+':'+prefix[6:],sources=sources,raids=raids,configs=configs,missions=missions,creditRewards=credit,legacyPointEffects=scoring)
 out.write_bytes(gzip.compress(json.dumps(result,separators=(',',':')).encode(),mtime=0))
 return dict(version=result['version'],raids=len(raids),missions=len(missions),creditNodes=len(credit),capKeys=sorted(caps),bytes=out.stat().st_size)

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('cache',type=Path);parser.add_argument('protos',type=Path);args=parser.parse_args()
 print(json.dumps(build(args.cache,args.protos,Path(__file__).resolve().parents[1]/'helper/smart-credit-raid-catalogue.json.gz')))
