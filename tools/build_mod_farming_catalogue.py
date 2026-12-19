"""Pin native mission previews and public mystery-mod/set definitions."""
import argparse,gzip,json,hashlib
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('campaign',type=Path);p.add_argument('mods',type=Path);a=p.parse_args();tables={};sources={}
for name,path in [('campaign',a.campaign)]+[(n,a.mods/(n+'.json')) for n in ('mysteryStatMod','statMod','statModSet')]:
 raw=path.read_bytes();d=json.loads(raw);tables[name]=d['data'];sources[name]=dict(version=d['version'],sha256=hashlib.sha256(raw).hexdigest())
mystery={r['id']:r for r in tables['mysteryStatMod']};nodes={}
for c in tables['campaign']:
 for m in c.get('campaignMap',[]):
  for d in m.get('campaignNodeDifficultyGroup',[]):
   for n in d.get('campaignNode',[]):
    for mission in n.get('campaignNodeMission',[]):
     cost=mission.get('entryCostRequirement',[]);rewards=[r for r in mission.get('rewardPreview',[]) if r['type']==16 and r['id'] in mystery]
     if len(cost)!=1 or cost[0]['id']!='MOD' or cost[0]['type']!=8 or cost[0]['minQuantity']!=cost[0]['maxQuantity'] or len(rewards)!=1:continue
     reward=rewards[0];mod=mystery[reward['id']]
     if mod['minRarity']!=5 or mod['maxRarity']!=5 or reward['minQuantity']!=1 or reward['maxQuantity']!=1:continue
     key=':'.join(map(str,[c['id'],m['id'],n['id'],d['campaignNodeDifficulty'],mission['id']]))
     nodes[key]=dict(cost=cost[0]['minQuantity'],setId=mod['setId'],rarity=5,previewId=reward['id'])
result=dict(sources=sources,nodes=nodes,definitions={r['id']:dict(rarity=r['rarity'],setId=r['setId'],slot=r['slot']) for r in tables['statMod']},sets={r['id']:dict(nameKey=r['name'],icon=r['icon']) for r in tables['statModSet']})
out=Path(__file__).resolve().parents[1]/'helper/mod-farming-catalogue.json.gz';out.write_bytes(gzip.compress(json.dumps(result,separators=(',',':')).encode(),mtime=0));print(dict(nodes=len(nodes),bytes=out.stat().st_size))
