"""Build route hints from native mission previews; previews never establish kill counts."""
import argparse,gzip,json
from pathlib import Path
repo=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--campaign',type=Path,default=repo.parents[1]/'work/analysis/campaign.json')
parser.add_argument('--output',type=Path,default=repo/'helper/quest-enemy-preview-routes.json.gz')
args=parser.parse_args()
source=json.loads(args.campaign.read_text(encoding='utf8'))
with gzip.open(repo/'helper/quest-combat-catalogue.json.gz','rt',encoding='utf8') as handle:units=json.load(handle)['units']
routes={};evidence={}
for campaign in source['data']:
 if campaign['id'] not in ('C01L','C01D','C01H'):continue
 for stage in campaign['campaignMap']:
  for group in stage['campaignNodeDifficultyGroup']:
   for node in group['campaignNode']:
    for mission in node['campaignNodeMission']:
     key=':'.join(map(str,(campaign['id'],stage['id'],node['id'],group['campaignNodeDifficulty'],mission['id'])))
     previews=[];categories=set()
     for enemy in mission.get('enemyUnitPreview',[]):
      definition=enemy.get('baseEnemyItem',{}).get('id','')
      base=definition.split(':',1)[0]
      if base.startswith('PVE_'):base=base[4:]
      meta=units.get(base)
      if not meta:continue
      previews.append(definition);categories.update(meta.get('categories',[]))
     if not previews:continue
     evidence[key]=previews
     for tag in categories:routes.setdefault(tag,set()).add(key)
result=dict(version=source.get('version'),policy='Native enemy preview hints only; use BattleStart definitions for actual enemy counts.',routes={tag:sorted(keys) for tag,keys in sorted(routes.items())},missionPreviews=evidence)
with gzip.open(args.output,'wt',encoding='utf8') as handle:json.dump(result,handle,separators=(',',':'))
print(json.dumps(dict(missions=len(evidence),categories=len(routes),output=str(args.output))))
