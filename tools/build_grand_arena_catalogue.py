"""Extract exact map -> saved-defense configuration/zone identifiers."""
import argparse,gzip,hashlib,json
from pathlib import Path

def build(source):
 raw=source.read_bytes();data=json.loads(raw)
 return dict(version=data['version'],source='https://raw.githubusercontent.com/swgoh-utils/gamedata/main/territoryTournamentDefinition.json',sha256=hashlib.sha256(raw).hexdigest(),maps={row['id']:dict(configId=row.get('savedSquadConfigId',''),restrictAttackSetup=row.get('restrictSetupDuringAttackPhase',True),zones={z['zoneDefinition']['zoneId']:z['saveSquadZoneNumber'] for z in row.get('duelZoneDefinition',[])}) for row in data['data']})

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('source',type=Path);args=parser.parse_args()
 with gzip.open(Path(__file__).resolve().parents[1]/'helper'/'grand-arena-catalogue.json.gz','wt',encoding='utf8') as f:json.dump(build(args.source),f,separators=(',',':'))
