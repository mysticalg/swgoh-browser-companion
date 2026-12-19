"""Extract exact map -> saved-defense configuration/zone identifiers."""
import argparse,gzip,hashlib,json
from pathlib import Path

def build(source):
 raw=source.read_bytes();data=json.loads(raw)
 rules={};conflicts=set()
 for row in data['data']:
  config=row.get('savedSquadConfigId')
  if not config:continue
  combat={z['zoneDefinition']['zoneId']:z.get('combatType') for z in row.get('conflictZoneDefinition',[])}
  for zone in row.get('duelZoneDefinition',[]):
   number=str(zone['saveSquadZoneNumber']);key=(config,number)
   rule=dict(combatType=combat.get(zone['zoneDefinition'].get('linkedConflictId')),entry=zone.get('defenseEntryCategoryAllowed'))
   target=rules.setdefault(config,{})
   if number in target and target[number]!=rule:conflicts.add(key)
   else:target[number]=rule
 for config,number in conflicts:rules[config].pop(number,None)
 maps={}
 for row in data['data']:
  entry=dict(configId=row.get('savedSquadConfigId',''),restrictAttackSetup=row.get('restrictSetupDuringAttackPhase',True),zones={z['zoneDefinition']['zoneId']:z['saveSquadZoneNumber'] for z in row.get('duelZoneDefinition',[])})
  # Absence is unknown: never invent a zero-duration enrollment cutoff.
  for key in ('noJoinDuration','matchmakingDuration'):
   value=row.get(key)
   if type(value) is int and value>=0:entry[key]=value
  maps[row['id']]=entry
 return dict(version=data['version'],source='https://raw.githubusercontent.com/swgoh-utils/gamedata/main/territoryTournamentDefinition.json',sha256=hashlib.sha256(raw).hexdigest(),configRules=rules,maps=maps)

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('source',type=Path);args=parser.parse_args()
 with gzip.open(Path(__file__).resolve().parents[1]/'helper'/'grand-arena-catalogue.json.gz','wt',encoding='utf8') as f:json.dump(build(args.source),f,separators=(',',':'))
