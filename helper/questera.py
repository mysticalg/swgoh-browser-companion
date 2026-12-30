"""Objective-directed Era levels using owned native recipe inputs only."""
import gzip,json,re
from pathlib import Path
import objectives,activities,traincraft,job_control,questcombat
from protocol import decode,first,text,field,account_snapshot,ALLOWED_METHODS,RpcError
from farming import balance
from operation_log import emit
from free_rewards import seconds

with gzip.open(Path(__file__).with_name('era-upgrade-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
ALLOWED_METHODS.add(('SagaRpc','LevelUpEraUnit'))
NAMED=re.compile(r'Upgrade (.+?) to Era Level (\d+)\.?',re.I)
GENERIC=re.compile(r"Upgrade a unit['’]s Era Level\.?",re.I)

def levels(initial):
 status=decode(first(initial,84,b''))
 return text(status,1),{text(decode(r),1):first(decode(r),2) for r in status.get(3,[])}

def active_era_units(initial,profile):
 """Current Era units use the separate Era-level upgrade route."""
 identity=text(decode(first(initial,84,b'')),1)
 era=DATA['eras'].get(identity);schedule=activities.ERAS.get(identity)
 if not era or not schedule or not int(schedule['start'])<=profile['serverTime']*1000<int(schedule['end']):return frozenset()
 return frozenset(era['eraUnitId'])

def character_level(parent):
 """A collection gate on a known character reward does not gate Era progress."""
 import character_quests
 key=parent.get('id')
 info=character_quests.INDEX.get(key)
 if not info or parent.get('type')!=8 or not parent.get('characterQuest'):return False
 meta=character_quests.CHALLENGES[key]
 gate=meta['claimRequirement']['requirementItem'][0]
 locks=parent.get('shardRequirements') or []
 if (len(locks)!=1 or locks[0].get('type')!=115 or locks[0].get('base')!=info['base']
     or locks[0].get('quantity')!=gate['value'] or meta.get('claimDisabled')):return False
 collected=locks[0].get('collected')
 if type(collected)!=int:return False
 reason=f"Requires {gate['value']} {info['base']} shards; {collected} collected" if collected<gate['value'] else None
 return parent.get('claimBlocked')==reason

def plans(initial,profile):
 if not initial.get(21):return []
 rows=[];names={m.get('name',base).casefold():base for base,m in questcombat.DATA['units'].items()}
 for parent in objectives.overview(initial,profile['serverTime']):
  if any(parent.get(k) for k in ('claimed','ready','progressComplete','passGated')):continue
  if (parent.get('claimBlocked') or parent.get('shardRequirements')) and not character_level(parent):continue
  for task in parent.get('tasks') or [parent]:
   desc=task.get('description','');match=NAMED.fullmatch(desc);generic=GENERIC.fullmatch(desc)
   if not (match or generic) or task.get('claimed') or task.get('current',0)>=task.get('target',0):continue
   base=names.get(match[1].casefold()) if match else None
   if match and base is None:continue
   if parent.get('characterQuest') and (not match or base!=parent['characterQuest']['base'] or int(match[2])!=task.get('target')):continue
   rows.append(dict(id=task['id'],parentId=parent['id'],activity=desc,base=base,level=int(match[2]) if match else None,current=task.get('current',0),target=task['target']))
 return sorted(rows,key=lambda r:(r['level'] or 0,r['id']))

def quote(initial,profile,lesson,*,shortfalls=None):
 era_id,current=levels(initial);era=DATA['eras'].get(era_id);schedule=activities.ERAS.get(era_id)
 if not era or not schedule or not int(schedule['start'])<=profile['serverTime']*1000<int(schedule['end']):return None
 roster=[decode(r) for r in decode(first(initial,5,b'')).get(1,[])];materials=traincraft.counts(decode(first(initial,5,b'')),5);choices=[]
 definitions={r['level']:r for r in era['eraLevel']}
 for unit in roster:
  base=text(unit,2).split(':')[0]
  if base not in era['eraUnitId'] or lesson.get('base') not in (None,base):continue
  release=seconds(schedule.get('unitRelease',{}).get(base,0))
  if not 0<release<=profile['serverTime']:continue
  # Fresh owned Era units have no EraUnitStatus row until their first upgrade.
  before=current.get(base,0);target=lesson['level'] if lesson['level'] is not None else before+1
  if type(before)!=int or not 0<=before<target<=max(definitions,default=0):continue
  costs={};needed={};valid=True
  for level in range(before+1,target+1):
   gate=definitions.get(level,{});recipe=DATA['recipes'].get(gate.get('upgradeRecipeId'),{})
   if gate.get('requiredRarity',99)>first(unit,8) or recipe.get('type')!=12 or recipe.get('craftRequirement') or recipe.get('unlockLevel',0)>profile.get('level',0) or recipe.get('requiredEraLevel',0)>before or not recipe.get('ingredients'):
    valid=False;break
   for item in recipe['ingredients']:
    qty=item.get('minQuantity',0)
    if type(qty)!=int or qty<=0 or qty!=item.get('maxQuantity'):valid=False;break
    if item.get('type')==3 and item.get('id')=='ERA_UPGRADE_CURRENCY':costs[50]=costs.get(50,0)+qty
    elif item.get('type')==7:needed[item['id']]=needed.get(item['id'],0)+qty
    else:valid=False;break
   if not valid:break
  if not valid:continue
  deficits=[dict(name='Era upgrade currency',required=v,owned=balance(profile,k)) for k,v in costs.items() if balance(profile,k)<v]
  if any(materials.get(k,0)<v for k,v in needed.items()):
   from rewards import item_name
   deficits.extend(dict(name=item_name('material',k) or k,required=v,owned=materials.get(k,0)) for k,v in needed.items() if materials.get(k,0)<v)
  if deficits:
   if shortfalls is not None:shortfalls.extend(deficits)
   continue
  # Native PerformEraLevelUpgrade passes UnitDO.Definition.BaseId, not its
  # owned inventory UUID, despite the request field being named UnitId.
  choices.append(dict(unitId=base,base=base,name=questcombat.DATA['units'].get(base,{}).get('name',base),beforeLevel=before,level=target,costs=costs,materials=needed))
 return min(choices,key=lambda r:(r['costs'].get(50,0),sum(r['materials'].values()),r['base']),default=None)

def attach_character_levels(initial,profile):
 """Add a read-only recipe explanation to pending named Era level cards."""
 for row in profile.get('objectives',[]):
  if row.get('claimed') or row.get('progressComplete') or not character_level(row):continue
  info=row['characterQuest'];match=NAMED.fullmatch(row.get('description',''))
  if not match or match[1]!=info['name'] or int(match[2])!=row['target']:continue
  missing=[]
  option=quote(initial,profile,dict(base=info['base'],level=row['target']),shortfalls=missing)
  row['eraUpgrade']=dict(available=bool(option),shortfalls=missing)

def run(session,payload,progress):
 if set(payload)-{'maxUpgrades','characterBase'}:raise ValueError('Unknown Era-level quest option')
 character_base=payload.get('characterBase')
 if character_base is not None and (not isinstance(character_base,str) or not 1<=len(character_base)<=100):raise ValueError('Choose a valid character quest line')
 maximum=payload.get('maxUpgrades',10)
 if type(maximum)!=int or not 1<=maximum<=100:raise ValueError('Choose 1–100 Era upgrades')
 profile=account_snapshot(session);results=[];spent={};error=None;done=set();upgraded=0
 for _ in range(maximum):
  job_control.checkpoint();lesson=next((r for r in plans(session._initial,profile) if r['id'] not in done and (character_base is None or r.get('base')==character_base)),None)
  if lesson is None:break
  done.add(lesson['id']);row=quote(session._initial,profile,lesson)
  if row is None:
   results.append(dict(activity=lesson['activity'],questId=lesson['id'],status='blocked',reason='No active owned Era unit can reach the required level with its current stars and owned recipe inputs'));continue
  before_currency={c['type']:c['quantity'] for c in profile.get('currencies',[])};before_materials=traincraft.counts(decode(first(session._initial,5,b'')),5)
  emit(f"Era quest: {row['name']} · Era level {row['beforeLevel']} → {row['level']} · {row['costs'].get(50,0)} Era upgrade currency")
  try:session.rpc('SagaRpc','LevelUpEraUnit',field(1,row['unitId'])+field(2,row['level']))
  except RpcError as failure:
   results.append(dict(activity=lesson['activity'],questId=lesson['id'],base=row['base'],level=row['level'],status='server-declined',reason=f'Server code {failure.code}; not retried'))
   if failure.code in (4,5):error='Era upgrade session needs attention; stopped without retrying'
   break
  except job_control.JobCancelled:raise
  except Exception:error='Era upgrade could not be confirmed; stopped without retrying';break
  try:profile=account_snapshot(session)
  except Exception:error='Era upgrade result could not be confirmed; stopped without retrying';break
  _,after_levels=levels(session._initial);after_materials=traincraft.counts(decode(first(session._initial,5,b'')),5)
  for k,v in before_currency.items():
   debit=max(0,v-balance(profile,k))
   if debit:spent[k]=spent.get(k,0)+debit
  valid=after_levels.get(row['base'])==row['level'] and all(before_currency.get(k,0)-balance(profile,k)==qty for k,qty in row['costs'].items())
  valid=valid and all(v-balance(profile,k)==row['costs'].get(k,0) for k,v in before_currency.items())
  valid=valid and all(before_materials.get(k,0)-after_materials.get(k,0)==qty for k,qty in row['materials'].items())
  state=next((decode(raw) for raw in session._initial.get(21,[]) if text(decode(raw),1)==lesson['id']),{})
  advanced=bool(state) and (first(state,2)>lesson['current'] or bool(first(state,4)))
  if not valid:error='Era upgrade level or recipe costs did not match the preview; stopped without retrying'
  results.append(dict(activity=lesson['activity'],questId=lesson['id'],status='progress verified' if valid and advanced else 'unverified',before=lesson['current'],current=first(state,2),beforeLevel=row['beforeLevel'],level=after_levels.get(row['base']),base=row['base'],costs=row['costs'],materials=row['materials']))
  if not advanced:error=error or 'Era upgrade succeeded but its quest counter did not advance; stopped without retrying'
  if error:break
  upgraded+=1;emit(f"{lesson['activity']}: {lesson['current']} → {first(state,2)}/{lesson['target']} · Era level and recipe costs verified",'success')
  progress(dict(current=lesson['activity'],results=list(results),upgraded=upgraded,spent=dict(spent),crystalsSpent=spent.get(2,0),running=True))
 return profile,dict(results=results,upgraded=upgraded,spent=spent,crystalsSpent=spent.get(2,0),error=error,running=False)
