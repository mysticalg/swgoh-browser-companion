"""Advance alignment collection quests by unlocking relevant owned-shard units."""
import re
import objectives,unlocks,traincraft,job_control
from events import UNITS
from protocol import account_snapshot,decode,first,field
from farming import balance
from rewards import RewardTotals
from operation_log import emit

COLLECT=re.compile(r'(?:Collect|Activate) \d+ (light side|dark side) (characters?|ships?)\.?',re.I)
ACTIVATE=re.compile(r'Activate .+?\.?',re.I)

def plans(initial,profile):
 if not initial.get(21):return []
 rows=[]
 for parent in objectives.overview(initial,profile['serverTime']):
  if parent.get('claimed') or parent.get('ready') or parent.get('passGated') or parent.get('claimBlocked') or parent.get('shardRequirements'):continue
  for task in parent.get('tasks') or [parent]:
   match=COLLECT.fullmatch(task.get('description',''));base=None
   if not match and ACTIVATE.fullmatch(task.get('description','')):base=objectives.native_unit_target(task.get('link',''))
   if not (match or base) or task.get('claimed') or task.get('target',0)<=task.get('current',0):continue
   row=dict(parentId=parent['id'],id=task['id'],activity=task['description'],current=task.get('current',0),target=task['target'])
   if match:row.update(alignment='alignment_light' if match[1].lower()=='light side' else 'alignment_dark',unitType=2 if match[2].lower().startswith('ship') else 1)
   elif UNITS.get(base,{}).get('type') in (1,2):row.update(base=base,unitType=UNITS[base]['type'])
   else:continue
   rows.append(row)
 return sorted(rows,key=lambda row:(row['target']-row['current'],row['id']))

def eligible_bases(row):
 if row.get('base'):return {row['base']}
 return {base for base,unit in UNITS.items() if unit.get('type')==row['unitType'] and row['alignment'] in unit.get('categories',[])}

def run(session,payload,progress):
 if set(payload)-{'creditLimit','shipCreditLimit','maxUnlocks'}:raise ValueError('Unknown collection quest option')
 limits={1:payload.get('creditLimit',0),19:payload.get('shipCreditLimit',0)};maximum=payload.get('maxUnlocks',20)
 if any(type(value)!=int or not 0<=value<=10**12 for value in limits.values()) or type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Choose valid collection upgrade limits')
 profile=account_snapshot(session);spent={1:0,19:0,2:0};results=[];count=0;error=None;excluded=set();totals=RewardTotals()
 paused=getattr(session,'_quest_collection_paused',set());session._quest_collection_paused=paused
 for _ in range(maximum):
  job_control.checkpoint();rows=plans(session._initial,profile)
  row=next((r for r in rows if r['id'] not in excluded and (r['id'],r['current']) not in paused),None)
  if not row:break
  bases=eligible_bases(row)
  preview=dict(profile,currencies=[dict(c,quantity=min(c['quantity'],max(0,limits[c['type']]-spent[c['type']]))) if c['type'] in limits else c for c in profile['currencies']])
  quote=unlocks.unlock_quote(session._initial,preview,bases=bases)
  unit=next(iter(quote['units']),None)
  if not unit:
   excluded.add(row['id']);results.append(dict(activity=row['activity'],questId=row['id'],status='blocked',reason='No matching new unit can be unlocked with owned shards and the remaining currency limits'));continue
  before={c['type']:c['quantity'] for c in profile['currencies']};materials=traincraft.counts(decode(first(session._initial,5,b'')),5)
  expected={kind:sum(c['quantity'] for c in unit['costs'] if c['currency']==kind) for kind in (1,19)}
  emit('Collection quest: '+row['activity']+' · unlock '+unit['name'])
  try:
   session.rpc('CraftingRpc','Craft',field(1,unit['recipe']));profile=account_snapshot(session)
  except Exception:
   error='Collection unlock could not be confirmed; stopped without retrying';break
  for kind in spent:spent[kind]+=max(0,before.get(kind,0)-balance(profile,kind))
  after_materials=traincraft.counts(decode(first(session._initial,5,b'')),5)
  currency_match=all(before.get(kind,0)-balance(profile,kind)==expected.get(kind,0) for kind in set(before)|{c['type'] for c in profile['currencies']})
  shards_match=all(materials.get(shard['id'],0)-after_materials.get(shard['id'],0)==shard['quantity'] for shard in unit['shards'])
  acquired=any(u['definition']==unit['base'] for u in profile['roster'])
  if not acquired or not currency_match or not shards_match or any(spent[kind]>limits[kind] for kind in limits):
   error='Collection unlock result or cost did not match the preview; stopped without retrying'
   results.append(dict(activity=row['activity'],questId=row['id'],base=unit['base'],status='unverified',reason=error));break
  count+=1;category='Ships' if row['unitType']==2 else 'Characters';totals.add(category,unit['base'],unit['name'],1)
  parent=next((q for q in objectives.overview(session._initial,profile['serverTime']) if q['id']==row['parentId']),{})
  after=next((t for t in parent.get('tasks',[]) if t['id']==row['id']),{}) if parent.get('tasks') else parent
  advanced=after.get('current',0)>row['current'] or parent.get('claimed',False)
  reason=None if advanced else 'Unit unlock verified but the collection counter did not increase; no further unlock attempted for this quest state'
  results.append(dict(activity=row['activity'],questId=row['id'],base=unit['base'],status='progress verified' if advanced else 'blocked',before=row['current'],current=after.get('current'),target=row['target'],reason=reason))
  emit(f"{row['activity']}: {row['current']} → {after.get('current',0)}/{row['target']} · {unit['name']} unlocked",'success',[dict(category=category,id=unit['base'],name=unit['name'],quantity=1)],'Rewards')
  if not advanced:paused.add((row['id'],row['current']));excluded.add(row['id']);emit(reason,'warning')
  progress(dict(results=list(results),unlocked=count,creditsSpent=spent[1],shipMaterialsSpent=spent[19],crystalsSpent=spent[2],running=True,**totals.snapshot()))
 return profile,dict(results=results,unlocked=count,creditsSpent=spent[1],shipMaterialsSpent=spent[19],crystalsSpent=spent[2],running=False,error=error,**totals.snapshot())
