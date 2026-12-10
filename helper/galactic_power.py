"""Local roster Galactic Power; no RPCs or account uploads.

Native PowerCalculator 0x1036AD0 and current game tables/configuration.
Formula/table reference: MIT swgoh-utils/swgoh-stat-calc (attribution in
third_party/swgoh-stat-calc.LICENSE). Decimal arithmetic matches the native
positive decimal accumulation followed by integer truncation.
"""
import gzip,json
from decimal import Decimal
from pathlib import Path
from protocol import decode,first,text
with gzip.open(Path(__file__).with_name('galactic-power-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
RARITIES={i:name+'_STAR' for i,name in enumerate(('ONE','TWO','THREE','FOUR','FIVE','SIX','SEVEN'),1)}

class UnsupportedPower(ValueError):pass

def number(table,key):
 try:return Decimal(str(table[str(key)]))
 except (KeyError,ValueError):raise UnsupportedPower('Missing power table entry: '+str(key)) from None

def skill_power(unit):
 table=DATA['tables']['galactic_power_per_tagged_ability_level_table'];normal=DATA['xp']['crew_rating_per_ability_level'];total=Decimal(0);reinforcement=Decimal(0)
 for raw in unit.get(16,[]):
  skill=decode(raw);id=text(skill,1);tier=first(skill,2)&0xffffffff;tier=tier-(1<<32) if tier>=1<<31 else tier;rank=tier+2
  if id not in DATA['skills']:raise UnsupportedPower('Unknown skill power: '+id)
  tag=DATA['skills'][id].get(str(rank));value=number(table,tag) if tag else number(normal,rank)
  if tag and tag.startswith('reinforcement'):reinforcement+=value
  else:total+=value
 return total,reinforcement

def character(unit):
 tables=DATA['tables'];xp=DATA['xp'];level=first(unit,9);rarity=first(unit,8);tier=first(unit,19,1)
 if rarity not in RARITIES or not 1<=level<=90 or not 1<=tier<=13:raise UnsupportedPower('Unknown unit level, rarity or gear tier')
 value=number(xp['crew_rating_per_unit_level'],level)+number(tables['crew_rating_per_unit_rarity'],RARITIES[rarity])
 if tier>1:value+=number(tables['galactic_power_per_complete_gear_tier_table'],f'TIER_{tier-1:02}')
 seen=set()
 for raw in unit.get(18,[]):
  slot=first(decode(raw),2)
  if slot not in range(6) or slot in seen:raise UnsupportedPower('Unrecognized equipped gear slots')
  seen.add(slot);value+=number(tables['galactic_power_per_tier_slot_table'],f'{tier}:{slot+1}')
 ability,reinforcement=skill_power(unit);value+=ability+reinforcement
 value+=len(unit.get(23,[]))*number(tables['galactic_power_per_tagged_ability_level_table'],'ultimate')
 for raw in unit.get(21,[]):
  mod=decode(raw);definition=text(mod,2)
  if not definition.isdigit() or len(definition)!=3:raise UnsupportedPower('Unknown mod power definition')
  value+=number(tables['crew_rating_per_mod_rarity_level_tier'],f'{int(definition[1])}:{first(mod,4)}:{first(mod,5,1)}:0')
 relic=first(decode(first(unit,22,b'')),1,1)-2
 if relic>0:value+=number(tables['galactic_power_per_relic_tier'],relic)+level*number(tables['galactic_power_modifier_per_relic_tier'],relic)
 return int(value*Decimal(DATA['config']['galactic-power-character-final-power-modifier']))

def ship(unit,meta,characters):
 config=DATA['config'];tables=DATA['tables'];level=first(unit,9);rarity=first(unit,8)
 if rarity not in RARITIES:raise UnsupportedPower('Unknown ship rarity')
 base=meta['base'];level_gp=number(DATA['xp']['galactic_power_per_ship_level_table'],level);ability,reinforcement=skill_power(unit)
 rarity_factor=number(tables['crew_contribution_multiplier_per_rarity'],RARITIES[rarity])
 crew=meta['crew']
 if crew:
  if any(c not in characters or characters[c] is None for c in crew):raise UnsupportedPower('A ship crew member has no verified power')
  contribution=sum(characters[c] for c in crew)*number(tables['galactic_power_modifier_per_ship_crew_size_table'],len(crew))
 else:
  count=DATA['crewlessAbilityCounts'].get(base)
  if not count:raise UnsupportedPower('Crewless visible-ability count is unavailable')
  modifier=number(tables['galactic_power_modifier_per_ability_crewless_ships'],count)
  contribution=level_gp*Decimal(config['galactic-power-per-ship-level-simulated-crew-scalar'])
  contribution+=modifier*(ability*Decimal(config['galactic-power-per-ship-ability-simulated-crew-scalar'])+reinforcement*Decimal(config['galactic-power-per-ship-reinforcement-ability-simulated-crew-scalar']))
 return int((contribution*rarity_factor+level_gp+ability+reinforcement)*Decimal(config['galactic-power-ship-final-power-modifier']))

def roster(initial):
 units=[decode(r) for r in decode(first(initial,5,b'')).get(1,[])];result={};characters={}
 for unit in units:
  definition=text(unit,2);meta=DATA['units'].get(definition);base=definition.split(':')[0]
  if meta and meta['type']==2:continue
  try:
   if not meta:raise UnsupportedPower('Unit power metadata is unavailable')
   value=character(unit);result[base]=dict(galacticPower=value);characters[base]=value
  except (UnsupportedPower,ValueError) as e:result[base]=dict(galacticPower=None,powerUnavailable=str(e));characters[base]=None
 for unit in units:
  meta=DATA['units'].get(text(unit,2));base=text(unit,2).split(':')[0]
  if not meta or meta['type']!=2:continue
  try:result[base]=dict(galacticPower=ship(unit,meta,characters))
  except (UnsupportedPower,ValueError) as e:result[base]=dict(galacticPower=None,powerUnavailable=str(e))
 return result

def attach(initial,profile):
 if not profile.get('roster'):return profile
 values=roster(initial)
 for unit in profile['roster']:
  unit.pop('powerUnavailable',None);unit.update(values.get(unit.get('definition'),dict(galacticPower=None,powerUnavailable='Refresh to load unit power')))
 return profile
