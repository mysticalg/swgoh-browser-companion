"""Native TierMod requests only for explicit, recognized slicing quests."""
import gzip,json,re
from pathlib import Path
from protocol import decode,first,text,field,account_snapshot,finish_snapshot,ALLOWED_METHODS,RpcError
import objectives,traincraft,farming,job_control
from operation_log import emit
with gzip.open(Path(__file__).with_name('mod-quest-recipes.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
with gzip.open(Path(__file__).with_name('mod-promotions.json.gz'),'rt',encoding='utf8') as f:PROMOTIONS=json.load(f)['definitions']
ALLOWED_METHODS.update({('StatModRpc','TierMod'),('StatModRpc','PromoteMod')})
SLICE=re.compile(r'Slice a Rarity (\d) Tier ([A-E]) mod to (?:Rarity (\d) )?Tier ([A-E])',re.I)
SLICE_ANY=re.compile(r'Slice (?:a |any )?Mods? \d+ times\.?',re.I)
SLICE_TO=re.compile(r'Slice \d+ mods to ([56])([A-E]|\*)\.?',re.I)

def slice_description(value):return SLICE.search(value) or SLICE_ANY.fullmatch(value) or SLICE_TO.fullmatch(value)

def generic_slice(initial,profile,owned,credit_limit=None):
 """Choose an owned mod with a verified speed stat and a native tier recipe."""
 choices=[]
 for mod in mods(initial):
  definition=DATA.get(text(mod,2),{});tier=first(mod,5,1)
  if definition.get('rarity') not in (5,6) or first(mod,4)<15 or first(mod,11):continue
  recipe=definition.get('tiers',{}).get(str(tier));speed=verified_speed(mod,secondary_only=True)
  if not recipe or recipe.get('craftRequirement') or recipe.get('requiredEraLevel') or recipe.get('unlockLevel',0)>profile.get('level',0) or speed is None or speed<=0:continue
  materials=[];credits=0;valid=True
  for cost in recipe['ingredients']:
   quantity=cost['minQuantity']
   if quantity<=0 or quantity!=cost['maxQuantity']:valid=False;break
   if cost['type']==7:materials.append(dict(id=cost['id'],quantity=quantity,owned=owned.get(cost['id'],0)))
   elif cost['type']==3 and cost['id']=='GRIND':credits+=quantity
   else:valid=False;break
  if not valid:continue
  allowance=farming.balance(profile,1) if credit_limit is None else min(credit_limit,farming.balance(profile,1))
  affordable=credits<=allowance and all(m['owned']>=m['quantity'] for m in materials)
  choices.append(dict(modId=text(mod,1),definition=text(mod,2),tier=tier,target=tier+1,materials=materials,credits=credits,creditsAvailable=farming.balance(profile,1),blocked=None,speed=str(speed),selection='Highest verified secondary speed among affordable owned mods; native tier recipe only',affordable=affordable))
 if not choices:return dict(blocked='No unlocked level-15 five- or six-dot mod with verified positive secondary speed and a native next-tier recipe')
 return min(choices,key=lambda row:(not row['affordable'],-float(row['speed']),row['credits'],row['modId']))

def verified_speed(mod,secondary_only=False):
 from journey_state import stat_rows
 from decimal import Decimal
 value=Decimal(0)
 for raw in (mod.get(13,[]) if secondary_only else mod.get(12,[])+mod.get(13,[])):
  stats=stat_rows(field(19,first(decode(raw),2,b'')))
  if not stats or stats[0]['value'] is None:return None
  if stats[0]['id']==5:value+=Decimal(stats[0]['value'])
 return value if mod.get(12) else None
def mods(initial):
 inventory=decode(first(initial,5,b''))
 return [decode(r) for r in inventory.get(13,[])]+[decode(r) for u in inventory.get(1,[]) for r in decode(u).get(21,[])]
def plans(initial,profile,credit_limit=None):
 rows=[];owned=traincraft.counts(decode(first(initial,5,b'')),5)
 candidates=[]
 for parent in objectives.overview(initial,profile['serverTime']):
  if parent.get('passGated') or parent.get('claimBlocked'):continue
  # The headline can repeat its child's text. Execute/verify the native task
  # once, rather than treating headline and child as two separate slices.
  if not any(slice_description(t.get('description','')) for t in parent.get('tasks',[])):candidates.append(parent)
  for task in parent.get('tasks',[]):
   if task.get('target',0)>0:
    candidates.append(dict(parent,taskId=task.get('id'),description=task.get('description',''),claimed=parent['claimed'] or task.get('claimed',False),ready=task.get('current',0)>=task['target'],target=task['target'],tasks=[]))
 for q in candidates:
  if q['claimed'] or q.get('ready'):continue
  if q.get('target',1)<=0 and not q.get('tasks'):continue
  tasks=q.get('tasks',[])
  if tasks and all(t.get('claimed') or t.get('target',0)>0 and t.get('current',0)>=t['target'] for t in tasks):continue
  if SLICE_ANY.fullmatch(q.get('description','')):
   rows.append(dict(id=q['id'],taskId=q.get('taskId'),activity=q['description'],generic=True,**generic_slice(initial,profile,owned,credit_limit)));continue
  match=SLICE.search(q.get('description',''));counted=SLICE_TO.fullmatch(q.get('description',''))
  if counted:
   target_rarity=int(counted[1])
   if (target_rarity,counted[2])==(6,'*'):rarity=5;tier=5;target=1
   elif target_rarity==5 and counted[2].upper() in ('A','B','C','D'):rarity=5;target=ord('F')-ord(counted[2].upper());tier=target-1
   else:continue
  elif match:rarity=int(match[1]);tier=ord('F')-ord(match[2].upper());target=ord('F')-ord(match[4].upper());target_rarity=int(match[3] or rarity)
  else:continue
  promote=(rarity,tier,target_rarity,target)==(5,5,6,1)
  if not promote and (target_rarity!=rarity or target!=tier+1):continue
  eligible=[m for m in mods(initial) if DATA.get(text(m,2),{}).get('rarity')==rarity and first(m,5,1)==tier and first(m,4)>=15 and (promote or not first(m,11))]
  eligible=[m for m in eligible if verified_speed(m) is not None and verified_speed(m)>0]
  eligible.sort(key=lambda m:(-verified_speed(m),text(m,1)))
  if promote:
   # A promoted equipped mod must stay on a gear-12+ owner. Prefer the
   # highest verified speed, rather than spending rare materials by ID order.
   # A sell-lock protects a good mod from deletion; promotion preserves it.
   inventory=decode(first(initial,5,b''))
   low_gear={text(decode(m),1) for u in inventory.get(1,[]) if first(decode(u),19,1)<12 for m in decode(u).get(21,[])}
   eligible=[m for m in eligible if text(m,2) in PROMOTIONS and text(m,1) not in low_gear and verified_speed(m) is not None]
   eligible.sort(key=lambda m:(-verified_speed(m),text(m,1)))
  mod=next((m for m in eligible if promote or str(tier) in DATA[text(m,2)]['tiers']),None)
  if not mod:
   reason='No unlocked level-15 owned mod of the required rarity and tier with verified positive speed'
   if promote:reason='No level-15 five-dot A mod with verified stats and an unequipped or gear-12+ owner'
   rows.append(dict(id=q['id'],taskId=q.get('taskId'),activity=q['description'],rarity=rarity,tier=tier,target=target,targetRarity=target_rarity,method='PromoteMod' if promote else 'TierMod',blocked=reason));continue
  recipe=PROMOTIONS[text(mod,2)]['recipe'] if promote else DATA[text(mod,2)]['tiers'][str(tier)];materials=[];credits=0;valid=True
  if not recipe.get('ingredients') or recipe.get('craftRequirement') or recipe.get('requiredEraLevel') or recipe.get('unlockLevel',0)>profile.get('level',0):
   rows.append(dict(id=q['id'],taskId=q.get('taskId'),activity=q['description'],rarity=rarity,tier=tier,target=target,targetRarity=target_rarity,blocked='Native slicing recipe prerequisites are unavailable'));continue
  for c in recipe['ingredients']:
   qty=c['minQuantity']
   if qty<=0 or qty!=c['maxQuantity']:valid=False;break
   if c['type']==7:materials.append(dict(id=c['id'],quantity=qty,owned=owned.get(c['id'],0)))
   elif c['type']==3 and c['id']=='GRIND':credits+=qty
   else:valid=False;break
  if valid:
   row=dict(id=q['id'],taskId=q.get('taskId'),activity=q['description'],modId=text(mod,1),definition=text(mod,2),rarity=rarity,tier=tier,target=target,targetRarity=target_rarity,materials=materials,credits=credits,creditsAvailable=farming.balance(profile,1),blocked=None)
   if promote:row.update(method='PromoteMod',targetDefinition=PROMOTIONS[text(mod,2)]['target'],selection='Highest verified speed among eligible mods; sell-lock preserved',speed=str(verified_speed(mod)))
   rows.append(row)
 return rows
def needs(initial,profile):
 needed={}
 for row in plans(initial,profile):
  for m in row.get('materials',[]):needed[m['id']]=max(needed.get(m['id'],0),m['quantity'])
 return needed
def credit_reserve(initial,profile):
 return max([0]+[r['credits'] for r in plans(initial,profile) if not r['blocked']])
def quest_counter(quest,task_id=None):
 return next((t for t in quest.get('tasks',[]) if t.get('id')==task_id),{}) if task_id else quest

def run(session,payload,progress):
 if set(payload)-{'creditLimit','questId'}:raise ValueError('Unknown mod quest option')
 if 'creditLimit' in payload and (type(payload['creditLimit'])!=int or not 0<=payload['creditLimit']<=10**12):raise ValueError('Invalid mod upgrade credit limit')
 quest_id=payload.get('questId')
 if quest_id is not None and (not isinstance(quest_id,str) or not 1<=len(quest_id)<=300):raise ValueError('Choose a valid mod quest')
 profile=account_snapshot(session);results=[];error=None;spent=0;crystals_spent=0;budget=payload.get('creditLimit',farming.balance(profile,1))
 for _ in range(20):
  job_control.checkpoint()
  rows=plans(session._initial,profile,budget-spent);materials=traincraft.counts(decode(first(session._initial,5,b'')),5)
  if quest_id is not None:rows=[r for r in rows if quest_id in (r['id'],r.get('taskId'))]
  row=next((r for r in rows if not r['blocked'] and r['credits']<=min(farming.balance(profile,1),budget-spent) and all(materials.get(m['id'],0)>=m['quantity'] for m in r['materials'])),None)
  if not row:
   for r in rows:
    reasons=[f"{m['id']}: {m['owned']}/{m['quantity']}" for m in r.get('materials',[]) if m['owned']<m['quantity']]
    if r.get('credits',0)>r.get('creditsAvailable',0):reasons.append(f"Credits: {r['creditsAvailable']}/{r['credits']}")
    if r.get('credits',0)>budget-spent:reasons.append(f"Upgrade credit allowance: {budget-spent}/{r['credits']}")
    results.append(dict(activity=r['activity'],status='blocked',reason=r['blocked'] or '; '.join(reasons) or 'Required resources are unavailable'))
   break
  before_currency={c['type']:c['quantity'] for c in profile.get('currencies',[])}
  before_q={q['id']:q for q in objectives.overview(session._initial,profile['serverTime'])}
  try:
   emit('Slice mod for quest: '+row['activity']);session.rpc('StatModRpc',row.get('method','TierMod'),field(1,row['modId']));profile=account_snapshot(session)
   after=next((m for m in mods(session._initial) if text(m,1)==row['modId']),{});after_m=traincraft.counts(decode(first(session._initial,5,b'')),5)
   spent+=max(0,before_currency.get(1,0)-farming.balance(profile,1))
   crystals_spent+=max(0,before_currency.get(2,0)-farming.balance(profile,2))
   quoted={m['id']:m['quantity'] for m in row['materials']}
   valid=text(after,2)==row.get('targetDefinition',row['definition']) and first(after,5,1)==row['target'] and all(materials.get(id,0)-after_m.get(id,0)==quoted.get(id,0) for id in set(materials)|set(after_m)) and all(v-farming.balance(profile,k)==(row['credits'] if k==1 else 0) for k,v in before_currency.items())
   if row.get('targetDefinition'):valid=valid and text(after,2)==row['targetDefinition'] and first(after,4)==15
   after_q=next((q for q in objectives.overview(session._initial,profile['serverTime']) if q['id']==row['id']),{})
   before=quest_counter(before_q[row['id']],row.get('taskId'));after_count=quest_counter(after_q,row.get('taskId'))
   advanced=after_count.get('current',0)>before.get('current',0) or after_count.get('claimed',False)
   if not row.get('taskId'):
    before_tasks={t.get('id'):t.get('current',0) for t in before_q[row['id']].get('tasks',[])}
    advanced=advanced or any(t.get('current',0)>before_tasks.get(t.get('id'),0) for t in after_q.get('tasks',[]))
   results.append(dict(activity=row['activity'],questId=row.get('taskId') or row['id'],modId=row['modId'],method=row.get('method','TierMod'),status='progress verified' if valid and advanced else 'unverified',before=before.get('current',0),current=after_count.get('current'),credits=row['credits']))
   emit(f"{row['activity']}: {before.get('current',0)} → {after_count.get('current',0)}/{after_count.get('target',0)} · {row['credits']:,} credits · "+('slice and quest progress verified' if valid and advanced else 'slice or quest progress unverified'),'success' if valid and advanced else 'warning')
   if not valid or not advanced:error='Mod slice or quest progress could not be confirmed; stopped without retrying';break
  except job_control.JobCancelled:raise
  except RpcError as e:error=f'Mod slicing rejected by server code {e.code}; stopped without retrying';break
  except Exception:error='Mod slicing could not be confirmed; stopped without retrying';break
  progress(dict(results=list(results),running=True))
 return finish_snapshot(session,profile),dict(results=results,error=error,running=False,creditsSpent=spent,creditLimit=budget,crystalsSpent=crystals_spent)
