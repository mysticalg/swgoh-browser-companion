"""Repeat active event tiers with verified three-star progress and server SIM eligibility."""
import gzip,json,hashlib,job_control
from pathlib import Path
from protocol import decode,first,text,field,RpcError
from activities import MISSIONS,mission_key,ENERGY_IDS
from free_rewards import active,claim_all_free,seconds,CATALOGUE
from inbox import localize
from rewards import RewardTotals
from operation_log import emit
with gzip.open(Path(__file__).with_name('event-missions.json.gz'),'rt',encoding='utf8') as f:ENTRY=json.load(f)
with gzip.open(Path(__file__).with_name('unit-entry-catalogue.json.gz'),'rt',encoding='utf8') as f:UNITS=json.load(f)
CAPITAL_REINFORCEMENTS={1:1,2:1,3:2,4:2,5:3,6:3,7:4} # reinforcement-unlock-by-rarity

# This is an event-specific correction. It must never put event missions into
# general energy farming or bypass the current GetEvents instance and limits.
try:
 with gzip.open(Path(__file__).with_name('event-sim-tiers.json.gz'),'rt',encoding='utf8') as f:SIM_TIERS=json.load(f)['missions']
except FileNotFoundError:SIM_TIERS={}

def sim_enabled(mission):
 if mission.get('grind'):return True
 key=':'.join(str(mission.get(k,'')) for k in ('campaign','map','node','difficulty','mission'))
 meta=SIM_TIERS.get(key)
 return bool(meta and not mission.get('conditionalCost') and all(mission.get(k)==v for k,v in meta.items()))

def limit_keys(mission):
 difficulty={4:'NORMAL_DIFF',5:'HARD_DIFF',6:'NIGHTMARE_DIFF',7:'SPECIAL_DIFF'}.get(mission['difficulty'])
 scope=f"PVE:{mission['campaign']}:{mission['map']}:{difficulty}:{mission['node']}"
 return {scope,scope+':'+mission.get('mission','')}

def attempt_usage(initial,mission,now):
 if not CATALOGUE.get('dailyCaps',{}).get(mission.get('cap'),{}).get('maxActions'):return None
 keys=limit_keys(mission)|{mission.get('cap')}
 used=0
 for raw in initial.get(33,[]):
  status=decode(raw)
  if text(status,1) in keys and (not first(status,5,1) or seconds(first(status,4))>now):
   used=max(used,first(status,2))
 return used

def entry_limit(initial,mission,now,*,_decode_row=None):
 decode_row=decode if _decode_row is None else _decode_row
 keys=limit_keys(mission)
 for raw in initial.get(33,[]):
  status=decode_row(raw)
  if text(status,1) not in keys and not (mission.get('cap') and text(status,1)==mission['cap']):continue
  expiry=seconds(first(status,4))
  if first(status,5,1) and expiry<=now:continue
  maximum=CATALOGUE.get('dailyCaps',{}).get(mission.get('cap'),{}).get('maxActions',0)
  if maximum and first(status,2)>=maximum:return dict(reason='Daily attempts used; waiting for reset',resetAt=expiry,attemptsUsed=first(status,2),attemptsMax=maximum)
 for raw in initial.get(31,[]):
  status=decode_row(raw);expiry=seconds(first(status,2))
  if (text(status,1) in keys or mission.get('cooldown') and text(status,1)==mission['cooldown']) and expiry>now:return dict(reason='Event is on cooldown',resetAt=expiry)
 return None

def character_event_tiers(initial,profile):
 """Last saved stars and attempts, independent of whether an event is still live."""
 bases={q['characterQuest']['base'] for q in profile.get('objectives',[]) if q.get('characterQuest')}
 if not bases:return []
 by_node={base+'_L80':base for base in bases}
 now=profile['serverTime'];rows=[]
 for raw in initial.get(62,[]):
  status=decode(raw);mission=MISSIONS.get(mission_key(decode(first(status,1,b''))))
  if not mission or mission['campaign']!='EVENTS' or mission['map']!='MARQUEE' or mission['node'] not in by_node:continue
  progress=first(status,2);limit=entry_limit(initial,mission,now) or {}
  rows.append(dict(base=by_node[mission['node']],tier=mission['mission'],stars=progress-4 if progress in (5,6,7) else 0,
                   unlocked=progress in (3,4,5,6,7),simUnlocked=progress==7 and sim_enabled(mission),
                   attempts=attempt_usage(initial,mission,now),maximum=CATALOGUE.get('dailyCaps',{}).get(mission['cap'],{}).get('maxActions'),
                   reason=limit.get('reason'),resetAt=limit.get('resetAt')))
 return sorted(rows,key=lambda row:(row['base'],row['tier']))

def event_summary(results,unavailable):
 completed=sum(r.get('mode')=='sim' and r.get('status')=='completed' for r in results)
 waiting=sum(r.get('status') in ('waiting','unsupported encounter') for r in results)
 attempts=sum(r.get('mode')=='sim' for r in results)
 return dict(simulated=completed,attempted=attempts,needsClear=waiting,unavailable=len(unavailable),
             capped=sum(bool(r.get('attemptsMax')) for r in unavailable),
             locked=sum(r.get('reason')=='Locked by the game' for r in unavailable))

def eligible_unit(unit,rules,commander=False):
 base=text(unit,2).split(':')[0];categories=set(UNITS.get(base,{}).get('categories',[]))
 for r in rules:
  wanted=set(r.get('commanderCategoryId' if commander else 'categoryId',[]));minimum=r.get('minimumUnitRarity',8);minimum=0 if minimum==8 else minimum
  if wanted and (not wanted<=categories if r.get('matchType',2)==1 else not wanted&categories):return False
  if set(r.get('excludeCategoryId',[]))&categories:return False
  if first(unit,8)<minimum or first(unit,9)<r.get('minimumUnitLevel',0) or first(unit,19,1)<r.get('minimumUnitTier',0) or first(decode(first(unit,22,b'')),1,1)<r.get('minimumRelicTier',1):return False
 return True

def legacy_entry(initial,entry):
 """Standard battles cannot use the account's currently active Era roster."""
 if any(r.get('eraExclusive') for r in entry.get('requirements',[])):return entry
 from activities import ERAS
 era=ERAS.get(text(decode(first(initial,84,b'')),1),{})
 tags={tag for base in era.get('units',[]) for tag in UNITS.get(base,{}).get('categories',[]) if tag.startswith('release_era_') and tag!='release_era_00_legacy'}
 if not tags:return entry
 return dict(entry,requirements=list(entry.get('requirements',[]))+[dict(excludeCategoryId=sorted(tags))])

def fleet_squad(initial,rules,squad_type,forced_capital=None,forced_cells=None):
 forced_cells=forced_cells or ([forced_capital] if forced_capital else []);fixed={c['cellIndex']:c for c in forced_cells};forced_capital=fixed.get(0,forced_capital)
 roster=[decode(raw) for raw in decode(first(initial,5,b'')).get(1,[])];owned={text(u,2).split(':')[0] for u in roster};capitals=[];ships=[]
 for unit in roster:
  meta=UNITS.get(text(unit,2).split(':')[0],{})
  if meta.get('type')!=2 or not set(meta.get('crew',[]))<=owned:continue
  capital=meta.get('capital',False)
  if eligible_unit(unit,rules,commander=capital):(capitals if capital else ships).append(unit)
 sort_key=lambda u:(first(u,8),first(u,9))
 capitals.sort(key=sort_key,reverse=True);ships.sort(key=sort_key,reverse=True)
 if forced_capital:
  stars={'ONE_STAR':1,'TWO_STAR':2,'THREE_STAR':3,'FOUR_STAR':4,'FIVE_STAR':5,'SIX_STAR':6,'SEVEN_STAR':7}.get(forced_capital['unitDefId'].split(':')[-1])
  if stars is None:return None
  capitals=[decode(field(1,forced_capital['unitId'])+field(2,forced_capital['unitDefId'])+field(8,stars))]
 if not capitals:return None
 maximum=min([4]+[r['maximumAllowedUnitQuantity'] for r in rules if r.get('maximumAllowedUnitQuantity',0)>0]);minimum=max([1]+[r.get('minimumRequiredUnitQuantity',0) for r in rules])
 required_capitals={required['id'].split(':')[0] for r in rules for required in r.get('mandatoryRosterUnit',[]) if UNITS.get(required['id'].split(':')[0],{}).get('capital')}
 if len(required_capitals)>1:return None
 if required_capitals:capitals=[u for u in capitals if text(u,2).split(':')[0] in required_capitals]
 if not capitals:return None
 max_reinforcement=min([CAPITAL_REINFORCEMENTS.get(first(capitals[0],8),0)]+[r['maximumReinforcement'] for r in rules if r.get('maximumReinforcement',-1)>=0]);min_reinforcement=max([0]+[r.get('minimumReinforcement',0) for r in rules])
 selected={0:capitals[0]}
 for slot,cell in fixed.items():
  if slot==0:continue
  if not 0<slot<maximum+max_reinforcement:return None
  selected[slot]=decode(field(1,cell['unitId'])+field(2,cell['unitDefId']))
 provided={c.get('inheritFromDefinitionId') or c['unitDefId'].split(':')[0] for c in fixed.values()}
 for r in rules:
  for required in r.get('mandatoryRosterUnit',[]):
   base=required['id'].split(':')[0]
   if base in provided:
    if required.get('slot',-1)>=0 and not any((c.get('inheritFromDefinitionId') or c['unitDefId'].split(':')[0])==base and c['cellIndex']==required['slot'] for c in fixed.values()):return None
    continue
   unit=next((u for u in capitals+ships if text(u,2).split(':')[0]==base),None)
   if unit is None:return None
   if UNITS.get(base,{}).get('capital'):
    if required.get('slot',0) not in (-1,0):return None
    selected[0]=unit;continue
   slot=required.get('slot',-1)
   if slot<0:slot=next((i for i in range(1,maximum+max_reinforcement) if i not in selected),maximum+max_reinforcement)
   if slot==0 or slot>=maximum+max_reinforcement or slot in selected and text(selected[slot],1)!=text(unit,1):return None
   selected[slot]=unit
 for unit in ships:
  if text(unit,2).split(':')[0] in provided:continue
  if any(text(u,1)==text(unit,1) for u in selected.values()):continue
  slot=next((i for i in range(1,maximum+max_reinforcement) if i not in selected),None)
  if slot is None:break
  selected[slot]=unit
 if sum(slot<maximum for slot in selected)<minimum or sum(slot>=maximum for slot in selected)<min_reinforcement:return None
 return b''.join(field(1,forced_cell_payload(fixed[slot]) if slot in fixed else field(1,text(u,1))+field(2,text(u,2))+field(3,slot)+field(12,3 if slot==0 else 1 if slot<maximum else 5)) for slot,u in sorted(selected.items()))+field(4,squad_type)

def era_squad(initial,entry,squad_type):
 from activities import ERAS
 status=decode(first(initial,84,b''));era=ERAS.get(text(status,1));rules=entry.get('requirements',[])
 if not era:return None
 from free_rewards import seconds
 import time
 now=time.time()
 # Era-exclusive requirements constrain owned Era units; loaned allies fill remaining slots.
 if any(r.get('mandatoryDatacron') or r.get('minimumGalacticPower',0)>0 or r.get('minimumAbilityLevelAvg',0)>0 or r.get('minimumAbilityLevelAll',0)>0 or r.get('minimumModRarity',8) not in (0,8) for r in rules):return None
 levels={text(decode(r),1):first(decode(r),2) for r in status.get(3,[])}
 owned=[decode(r) for r in decode(first(initial,5,b'')).get(1,[])]
 owned=[u for u in owned if text(u,2).split(':')[0] in era.get('units',[]) and seconds(era.get('unitRelease',{}).get(text(u,2).split(':')[0],0))<=now and eligible_unit(u,rules) and all(levels.get(text(u,2).split(':')[0],0)>=r.get('minimumEraLevel',0) for r in rules)]
 maximum=min([5]+[r['maximumAllowedUnitQuantity'] for r in rules if r.get('maximumAllowedUnitQuantity',0)>0]);minimum=max([1]+[r.get('minimumRequiredUnitQuantity',0) for r in rules]);minimum_owned=max([0]+[r.get('minimumOwnedUnitQuantity',0) for r in rules])
 required=[b['id'].split(':')[0] for r in rules for b in r.get('mandatoryRosterUnit',[])]
 if len(owned)<minimum_owned or any(not any(text(u,2).split(':')[0]==b for u in owned) for b in required):return None
 owned.sort(key=lambda u:(text(u,2).split(':')[0] not in required,-first(u,9)))
 cells=[(text(u,1),text(u,2)) for u in owned[:maximum]]
 from free_rewards import seconds
 import time
 now=time.time()
 for loan in era.get('loaned',[]):
  if len(cells)>=maximum:break
  if seconds(loan['expireTime'])<=now:continue
  id=loan['id']+':LOANED';cells.append((id,id))
 if len(cells)<minimum:return None
 return b''.join(field(1,field(1,id)+field(2,definition)+field(3,index)+field(12,2 if index==0 else 1)) for index,(id,definition) in enumerate(cells))+field(4,squad_type)

def partial_character_squad(initial,entry,squad_type):
 rules=entry.get('requirements',[]);cells=entry['forcedSquad']['cell'];fixed={c['cellIndex']:c for c in cells}
 if any(r.get('minimumGalacticPower',0)>0 or r.get('minimumAbilityLevelAvg',0)>0 or r.get('minimumAbilityLevelAll',0)>0 or r.get('minimumModRarity',8) not in (0,8) or r.get('mandatoryDatacron') for r in rules):return None
 maximum=min([5]+[r['maximumAllowedUnitQuantity'] for r in rules if r.get('maximumAllowedUnitQuantity',0)>0]);minimum=max([1]+[r.get('minimumRequiredUnitQuantity',0) for r in rules])
 if any(not 0<=i<maximum for i in fixed):return None
 provided={c.get('inheritFromDefinitionId') or c['unitDefId'].split(':')[0] for c in cells}
 candidates=[decode(r) for r in decode(first(initial,5,b'')).get(1,[])];candidates=[u for u in candidates if UNITS.get(text(u,2).split(':')[0],{}).get('type')==1 and text(u,2).split(':')[0] not in provided and eligible_unit(u,rules)]
 candidates.sort(key=lambda u:(first(u,9),first(u,19),first(u,8)),reverse=True);selected={}
 for rule in rules:
  for required in rule.get('mandatoryRosterUnit',[]):
   base=required['id'].split(':')[0];slot=required.get('slot',-1)
   if base in provided:
    if slot>=0 and not any((c.get('inheritFromDefinitionId') or c['unitDefId'].split(':')[0])==base and c['cellIndex']==slot for c in cells):return None
    continue
   unit=next((u for u in candidates if text(u,2).split(':')[0]==base),None)
   if unit is None:return None
   if slot<0:slot=next((i for i in range(maximum) if i not in fixed and i not in selected),maximum)
   if slot>=maximum or slot in fixed or slot in selected and text(selected[slot],1)!=text(unit,1):return None
   selected[slot]=unit
 for unit in candidates:
  if any(text(u,1)==text(unit,1) for u in selected.values()):continue
  slot=next((i for i in range(maximum) if i not in fixed and i not in selected),None)
  if slot is None:break
  selected[slot]=unit
 if len(selected)+len(fixed)<minimum:return None
 result={i:forced_cell_payload(c) for i,c in fixed.items()}
 result.update({i:owned_character_cell(u,i) for i,u in selected.items()})
 return b''.join(field(1,c) for i,c in sorted(result.items()))+field(4,squad_type)

def forced_cell_payload(c):
 return field(1,c['unitId'])+field(2,c['unitDefId'])+field(3,c['cellIndex'])+field(12,c.get('squadUnitType',1))+field(11,int(c.get('progressItem',False)))+field(16,int(c.get('selectable',True)))+field(17,int(c.get('overkillItem',False)))+field(18,c.get('inheritFromDefinitionId',''))+field(19,c.get('forcedUnitEraLevel',0))

def owned_character_cell(unit,slot):
 # SquadCellDO(UnitDO)1066500 sets DeathRequiredForEncounter=true;
 # GetProto106A9D3 serializes it as SquadCell.ProgressItem(tag11).
 # Event presets retain their own flag. Fleet/loaned overrides are separate.
 return field(1,text(unit,1))+field(2,text(unit,2))+field(3,slot)+field(11,1)+field(12,2 if slot==0 else 1)

def forced_source_shortfalls(initial,entry):
 roster={text(decode(r),2).split(':')[0]:decode(r) for r in decode(first(initial,5,b'')).get(1,[])};out=[]
 for cell in entry.get('forcedSquad',{}).get('cell',[]):
  source=cell.get('inheritFromDefinitionId','').split(':')[0]
  if not source:continue
  unit=roster.get(source)
  if not unit:out.append('Event preset requires owned source unit: '+source);continue
  for rule in entry.get('requirements',[]):
   stars=rule.get('minimumUnitRarity',8)
   if stars not in (0,8) and first(unit,8)<stars:out.append(f"{source} needs {stars} stars; has {first(unit,8)}")
   if first(unit,9)<rule.get('minimumUnitLevel',0):out.append(f"{source} needs level {rule['minimumUnitLevel']}")
   if first(unit,19,1)<rule.get('minimumUnitTier',1):out.append(f"{source} needs gear tier {rule['minimumUnitTier']}")
   if first(decode(first(unit,22,b'')),1,1)<rule.get('minimumRelicTier',1):out.append(f"{source} needs relic tier {max(0,rule['minimumRelicTier']-2)}")
   if any(rule.get(k,0)>0 for k in ('minimumGalacticPower','minimumAbilityLevelAvg','minimumAbilityLevelAll')) or rule.get('minimumModRarity',8) not in (0,8) or rule.get('mandatoryDatacron'):out.append('Additional source-unit power, ability, mod or datacron eligibility is not verified: '+source)
 return list(dict.fromkeys(out))

def event_squad(initial,entry,squad_type):
 if entry.get('forcedSquad'):
  cells=entry['forcedSquad']['cell']
  if forced_source_shortfalls(initial,entry):return None
  minimum=max([0]+[r.get('minimumRequiredUnitQuantity',0) for r in entry.get('requirements',[])])
  if len(cells)<minimum:
   if entry.get('combat')==2 and any(c.get('squadUnitType')==3 and c['cellIndex']==0 for c in cells):return fleet_squad(initial,entry.get('requirements',[]),squad_type,forced_cells=cells)
   if entry.get('combat')==1:return partial_character_squad(initial,entry,squad_type)
   return None
  return b''.join(field(1,forced_cell_payload(c)) for c in cells)+field(4,squad_type)
 if entry.get('supplied') or squad_type==7:return b''
 rules=entry.get('requirements',[])
 if any(r.get('eraExclusive') for r in rules):return era_squad(initial,entry,squad_type)
 if any(r.get('eraExclusive') or r.get('mandatoryDatacron') or r.get('minimumGalacticPower',0)>0 or r.get('minimumAbilityLevelAvg',0)>0 or r.get('minimumAbilityLevelAll',0)>0 or r.get('minimumModRarity',8) not in (0,8) for r in rules):return None
 if entry.get('combat')==2:return fleet_squad(initial,rules,squad_type)
 if entry.get('combat')!=1:return None
 candidates=[]
 for raw in decode(first(initial,5,b'')).get(1,[]):
  u=decode(raw);base=text(u,2).split(':')[0];meta=UNITS.get(base,{})
  if meta.get('type')!=1:continue
  if eligible_unit(u,rules):candidates.append(u)
 candidates.sort(key=lambda u:(first(u,9),first(u,19),first(u,8)),reverse=True)
 maximum=min([5]+[r['maximumAllowedUnitQuantity'] for r in rules if r.get('maximumAllowedUnitQuantity',0)>0]);minimum=max([1]+[r.get('minimumRequiredUnitQuantity',0) for r in rules])
 selected={}
 for r in rules:
  for required in r.get('mandatoryRosterUnit',[]):
   u=next((u for u in candidates if text(u,2).split(':')[0]==required['id'].split(':')[0]),None)
   if u is None:return None
   slot=required.get('slot',-1)
   if slot<0:slot=next((i for i in range(maximum) if i not in selected),maximum)
   if slot>=maximum or (slot in selected and selected[slot] is not u):return None
   selected[slot]=u
 for u in candidates:
  if any(text(existing,1)==text(u,1) for existing in selected.values()):continue
  slot=next((i for i in range(maximum) if i not in selected),None)
  if slot is None:break
  selected[slot]=u
 if len(selected)<minimum:return None
 return b''.join(field(1,owned_character_cell(u,slot)) for slot,u in sorted(selected.items()))+field(4,squad_type)

def squad_shortfalls(initial,entry):
 if entry.get('forcedSquad'):
  out=forced_source_shortfalls(initial,entry)
  if out:return out
  cells=entry['forcedSquad']['cell'];rules=entry.get('requirements',[]);minimum=max([0]+[r.get('minimumRequiredUnitQuantity',0) for r in rules])
  if len(cells)>=minimum:return []
  roster=[decode(r) for r in decode(first(initial,5,b'')).get(1,[])];owned={text(u,2).split(':')[0] for u in roster};provided={c.get('inheritFromDefinitionId') or c['unitDefId'].split(':')[0] for c in cells}
  candidates=[u for u in roster if UNITS.get(text(u,2).split(':')[0],{}).get('type')==entry.get('combat') and not UNITS.get(text(u,2).split(':')[0],{}).get('capital') and text(u,2).split(':')[0] not in provided and eligible_unit(u,rules)]
  eligible=[u for u in candidates if set(UNITS.get(text(u,2).split(':')[0],{}).get('crew',[]))<=owned]
  required=minimum-len(cells)
  if entry.get('combat')==2:
   maximum=min([4]+[r['maximumAllowedUnitQuantity'] for r in rules if r.get('maximumAllowedUnitQuantity',0)>0]);required=max(0,minimum-sum(c['cellIndex']<maximum for c in cells))+max(0,max([0]+[r.get('minimumReinforcement',0) for r in rules])-sum(c['cellIndex']>=maximum for c in cells))
  if len(eligible)<required:out.append(f"Partial preset needs {required} eligible owned {'ships including reinforcements' if entry.get('combat')==2 else 'characters'}; {len(eligible)} available")
  for u in candidates:
   missing=set(UNITS.get(text(u,2).split(':')[0],{}).get('crew',[]))-owned
   if missing:out.append(text(u,2).split(':')[0]+' needs unlocked crew: '+', '.join(sorted(missing)))
  return out or ['Partial preset squad requirements could not be verified']
 roster=[decode(r) for r in decode(first(initial,5,b'')).get(1,[])];out=[]
 for rule in entry.get('requirements',[]):
  count=sum(UNITS.get(text(u,2).split(':')[0],{}).get('type')==entry.get('combat') and eligible_unit(u,entry.get('requirements',[])) for u in roster)
  minimum=max(1,rule.get('minimumRequiredUnitQuantity',0));stars=rule.get('minimumUnitRarity',8)
  if count<minimum:
   tags=', '.join(t.replace('affiliation_','').replace('species_','').replace('selftag_','') for t in rule.get('categoryId',[])) or 'eligible units'
   out.append(f"{count}/{minimum} {tags} units meet the requirements"+(f' at {stars} stars' if 0<stars<8 else ''))
  for required in rule.get('mandatoryRosterUnit',[]):
   base=required['id'].split(':')[0]
   if not any(text(u,2).split(':')[0]==base and eligible_unit(u,[rule]) for u in roster):out.append(f'Required unit unavailable or below requirements: {base}')
 return out

def marquee_quests(initial,profile):
 return {key:dict(id=key,current=current,target=target) for key,(current,target) in marquee_counters(initial,profile['serverTime']).items()}

def event_plan(initial,events,profile,excluded=(),allow_refills=False):
 cleared=[];balances={e['type']:e['current'] for e in profile.get('energy',[])}
 tickets=next((c['quantity'] for c in profile.get('currencies',[]) if c.get('type')==15),0)
 for raw in initial.get(62,[]):
  status=decode(raw);identifier=decode(first(status,1,b''));mission=MISSIONS.get(mission_key(identifier))
  if first(status,2) in (3,4,5,6,7) and mission:cleared.append((mission,first(status,1),first(status,2)))
 rows=[]
 for raw in events.get(1,[]):
  event=decode(raw);id=text(event,1);name=localize(text(event,3)) or id
  instances=[decode(r) for r in event.get(10,[]) if active(first(decode(r),2),first(decode(r),3),profile['serverTime'])]
  if not instances or not id:continue
  if first(event,12)!=2:
   rows.append(dict(event=id,name=name,reason='Locked by the game'));continue
  options=[];reasons=set();limits=[];shortfalls=[]
  for instance in instances:
   if not text(instance,1):continue
   parent=decode(first(instance,7,b''))
   if text(parent,1) not in ('EVENTS','SHIP_EVENTS'):
    reasons.add('This activity does not use the standard event battle API');continue
   for m,identifier,progress in cleared:
    if any((first(parent,n) if n==4 else text(parent,n))!=m[k] for n,k in ((1,'campaign'),(2,'map'),(3,'node'),(4,'difficulty'))):continue
    limit=entry_limit(initial,m,profile['serverTime'])
    if limit:reasons.add(limit['reason']);limits.append(limit);continue
    challenge=(m['campaign'],m['map']) in {('EVENTS','CHALLENGES'),('SHIP_EVENTS','SHIP')}
    if m['conditionalCost']:reasons.add('Entry cost cannot yet be quoted');continue
    marquee=m['campaign']=='EVENTS' and (m['map']=='MARQUEE' or is_marquee(dict(event=id,name=name)))
    repeatable=sim_enabled(m)
    if progress>=4 and not repeatable:
     reasons.add('All unlocked non-repeatable tiers are already complete');continue
    mode='sim' if progress==7 and repeatable else 'win'
    if mode=='sim' and tickets<=0:reasons.add('No SIM tickets remain');continue
    squad=None
    if mode=='win':
     entry=ENTRY.get(mission_key(decode(identifier)),{})
     # Standard event squads cannot include the active Era roster. Explicit
     # Era-exclusive entries retain their native owned/loaned eligibility.
     entry=legacy_entry(initial,entry)
     squad=event_squad(initial,entry,first(event,14,4))
     if squad is None:
      shortfalls.extend(dict(tier=localize(m['nameKey']),requirement=r) for r in squad_shortfalls(initial,entry))
      reasons.add('No eligible fleet meets the ship, crew and reinforcement requirements' if entry.get('combat')==2 else 'No eligible squad meets the unlocked tier requirements');continue
    costs=[];valid=True
    for c in m['cost']:
     kind=ENERGY_IDS.get(c.get('id'));quantity=c.get('minQuantity',0)
     if c.get('type')!=8 or not kind or quantity<=0 or quantity!=c.get('maxQuantity'):reasons.add('Entry cost is not supported by this runner');valid=False;break
     if balances.get(kind,0)<quantity:reasons.add('Not enough available energy');valid=False;break
     costs.append(dict(type=kind,quantity=quantity))
    if valid:options.append(dict(event=id,name=name,instance=text(instance,1),mission=m['mission'],missionName=localize(m['nameKey']),identifier=identifier,costs=costs,mode=mode,squad=squad,progress=progress,isMarquee=marquee))
  pending=[o for o in options if (o['event'],o['mission']) not in excluded]
  if pending:
   sims=[o for o in pending if o['mode']=='sim']
   # An uncleared next tier cannot hide a cleared, repeatable tier below it.
   rows.append(max(sims,key=lambda o:o['mission']) if sims else min(pending,key=lambda o:o['mission']))
  elif not options:
   if limits:
    rows.append(dict(event=id,name=name,**limits[0]));continue
   priority=['No SIM tickets remain','No eligible fleet meets the ship, crew and reinforcement requirements','No eligible squad meets the unlocked tier requirements','Not enough available energy','Entry cost cannot yet be quoted','Entry cost is not supported by this runner','All unlocked non-repeatable tiers are already complete','This activity does not use the standard event battle API']
   rows.append(dict(event=id,name=name,reason=next((r for r in priority if r in reasons),'No unlocked tier is available'),requirements=shortfalls))
 return rows

def public_events(rows):
 from event_first_clears import _supported
 result=[]
 for row in rows:
  shown=dict(row)
  if row.get('mode')=='win' and not row.get('reason'):
   key=mission_key(decode(row.get('identifier',b'')))
   shown['reason']=('Free first clear available through Smart Complete' if _supported(key) and not row.get('costs')
                    else 'This encounter needs supported headless combat before completion')
  result.append({key:value for key,value in shown.items() if key not in ('identifier','squad')})
 return result

def marquee_counters(initial,now):
 from objectives import overview
 import re
 out={}
 for q in overview(initial,now,include_daily=True):
  if q['claimed'] or q.get('claimBlocked') or q.get('passGated'):continue
  for t in q.get('tasks') or [q]:
   if not t.get('id') or t.get('claimBlocked') or t.get('passGated'):continue
   if re.fullmatch(r'Complete \d+ Marquee battles\.?',t['description'],re.I) and not t['claimed'] and t['target']>0:out[t['id']]=(t['current'],t['target'])
 return out

def marquee_needed(initial,now):return any(current<target for current,target in marquee_counters(initial,now).values())

def is_marquee(row):return 'MARQUEE' in (row['event']+' '+row.get('name','')).upper()

def scan_events(session):
 profile=session.account();events=session.rpc('BattleRpc','GetEvents');rows=event_plan(session._initial,events,profile)
 return profile,dict(events=public_events(rows),eligible=sum('identifier' in r and r.get('mode')=='sim' for r in rows),checkedAt=profile['serverTime'])

def run_events(session,progress=lambda result:None,event_filter=None,max_battles=100,authentic_only=True,crystal_limit=0,claim_rewards=True):
 profile=session.account();events=session.rpc('BattleRpc','GetEvents');seen=set();declined=set();results=[];totals=RewardTotals();refill_spent=0
 token=job_control.current();job_id=token['id'] if token else None
 if not job_id or getattr(session,'_event_declined_job',None)!=job_id:
  session._event_declined_job=job_id;session._event_declined_entries=set()
 paused=session._event_declined_entries
 def entry_state(row):
  units=decode(first(session._initial,5,b'')).get(1,[])
  roster=hashlib.sha256(b''.join(sorted(units))).digest()
  attempts=attempt_usage(session._initial,MISSIONS[mission_key(decode(row['identifier']))],profile['serverTime'])
  return row['event'],row['instance'],row['identifier'],row.get('squad'),row['progress'],profile.get('level'),roster,attempts
 for _ in range(max_battles):
  rows=event_plan(session._initial,events,profile,seen,allow_refills=crystal_limit!=0);row=next((r for r in rows if 'identifier' in r and r['event'] not in declined and (event_filter is None or event_filter(r))),None)
  if not row:break
  seen.add((row['event'],row['mission']))
  key=entry_state(row)
  if key in paused:
   declined.add(row['event']);results.append(dict(name=row['name'],status='skipped',reason='This event entry was already rejected in this run; waiting for changed roster, level or event state'))
   emit(row['name']+': unchanged rejected entry skipped for this run');continue
  mission=MISSIONS.get(mission_key(decode(row['identifier'])))
  if row['mode']!='sim' or row.get('progress')!=7 or not mission or not sim_enabled(mission):
   from journeys import TIERS
   journey=mission_key(decode(row['identifier'])) in TIERS
   declined.add(row['event'])
   results.append(dict(name=row['name'],event=row['event'],mission=row['missionName'],
                       status='unsupported encounter' if journey else 'waiting',
                       reason='This Journey needs a played encounter before SIM.' if journey else 'Three stars on a repeatable tier are required for SIM.'))
   continue
  used_before=attempt_usage(session._initial,mission,profile['serverTime'])
  quests_before=marquee_quests(session._initial,profile) if row.get('isMarquee') else {}
  label=f"Event {row['name']} · {row['missionName']}"
  current=f"{label} · simulating · action {len(results)+1}/{max_battles} maximum"
  emit(current)
  progress(dict(current=current,results=list(results),running=True,**totals.snapshot()))
  payload=field(1,field(1,row['identifier'])+field(2,1)+field(3,row['event'])+field(4,row['instance']))+field(2,1)
  try:
   response=session.rpc('BattleRpc','RedeemGrindTicketsMulti',payload);receipt={1:response.get(2,[])};profile=session.account()
   single=RewardTotals();single.receive(receipt);totals.receive(receipt)
   after=next((first(decode(raw),2) for raw in session._initial.get(62,[]) if first(decode(raw),1)==row['identifier']),0)
   rewards_verified=bool(single.snapshot()['rewards'])
   quests_after=marquee_quests(session._initial,profile) if quests_before else {}
   quest_progress=[dict(id=id,before=q['current'],current=quests_after[id]['current'],target=q['target']) for id,q in quests_before.items() if q['current']<q['target'] and id in quests_after and quests_after[id]['target']==q['target'] and quests_after[id]['current']>q['current']]
   verified=rewards_verified or after>row['progress'] or bool(quest_progress)
   three_star=after==7
   saved_stars=after-4 if after in (5,6,7) else 0
   reason='Server confirmed 3/3 stars' if three_star else f'Server saved {saved_stars}/3 stars; three-star target not confirmed'
   if three_star and not verified:reason='Server still shows 3/3 stars; no new reward or quest progress confirmed'
   if quests_before and not quest_progress and any(q['current']<q['target'] for q in quests_before.values()):reason+='; Marquee quest did not advance; not repeating this tier'
   results.append(dict(name=row['name'],event=row['event'],mission=row['missionName'],missionId=mission_key(decode(row['identifier'])),mode=row['mode'],status='completed' if verified and three_star else 'partial' if verified else 'unverified',reason=reason,targetStars=3,stars=saved_stars,threeStarComplete=three_star,rewardsVerified=rewards_verified,mechanicsEvidence='native server simulation',serverProgress=after,simReady=three_star and sim_enabled(mission)))
   results[-1]['rewards']=single.snapshot()['rewards']
   if quest_progress:
    results[-1]['questProgress']=quest_progress
    results[-1]['reason']+='; Marquee quest '+', '.join(f"{q['before']}→{q['current']}/{q['target']}" for q in quest_progress)
   used_after=attempt_usage(session._initial,mission,profile['serverTime'])
   if verified:events=session.rpc('BattleRpc','GetEvents')
   # Repeat only when fresh server state confirms a consumed capped attempt.
   repeat_for_quest=bool(quest_progress) and any(q['current']<q['target'] for q in quests_after.values())
   repeat_for_attempts=not (quests_before and any(q['current']<q['target'] for q in quests_before.values())) and verified and three_star and used_before is not None and used_after is not None and used_after>used_before
   if repeat_for_quest or repeat_for_attempts:
    seen.discard((row['event'],row['mission']))
   continuation='Repeating because '+('Marquee quest advanced' if repeat_for_quest else f'limited attempts used {used_before}→{used_after}') if repeat_for_quest or repeat_for_attempts else 'Not repeating this tier in this event run'
   emit(label+': '+results[-1]['reason']+' · '+continuation,'success' if verified else 'warning')
  except RpcError as failure:
   declined.add(row['event'])
   results.append(dict(name=row['name'],event=row['event'],mission=row['missionName'],mode='sim',status='server-declined',code=failure.code,reason='The server reports insufficient entry resources or attempts.' if failure.code==40 else 'The server rejected this event request.'))
   if failure.code==9:
    paused.add(key)
    emit(row['name']+': entry rejected before battle start; no outcome sent, unchanged entry paused for this run','warning')
   else:profile=session.account()
   if failure.code in (4,5,6,11,12,50,51):break
  progress(dict(current=label,results=list(results),running=True,**totals.snapshot()))
 remaining=[r for r in event_plan(session._initial,events,profile,seen) if 'identifier' not in r]
 progress(dict(results=list(results),unavailable=public_events(remaining),phase='Claiming free rewards',running=True,**totals.snapshot()))
 if claim_rewards and any(r.get('status') in ('completed','partial') for r in results):profile,claims=claim_all_free(session)
 else:claims=dict(results=[],claimed=0,reason='No event progress confirmed; free rewards are handled by the selected reward stage' if claim_rewards else 'Separate reward pickup selected')
 final_rows=event_plan(session._initial,events,profile)
 preview=dict(events=public_events(final_rows),eligible=sum('identifier' in r and r.get('mode')=='sim' and r['event'] not in declined for r in final_rows),checkedAt=profile['serverTime'])
 return profile,dict(results=results,eventSummary=event_summary(results,remaining),unavailable=public_events(remaining),preview=preview,crystalsSpent=refill_spent,running=False,**totals.snapshot()),claims



def run_marquee(session,payload,progress):
 maximum=payload.get('maxBattles',100)
 if set(payload)-{'maxBattles'} or type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Choose 1–100 Marquee battles')
 profile,result,_=run_events(session,progress,event_filter=lambda row:row.get('isMarquee',False),max_battles=maximum)
 if any(r.get('mode')=='sim' for r in result.get('results',[])) and not any(r.get('status')=='completed' or r.get('questProgress') for r in result['results']):result['error']='Marquee entry was not confirmed; see the server response in the live log'
 return profile,result
