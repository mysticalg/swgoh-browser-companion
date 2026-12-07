"""Native TierMod requests only for explicit, recognized slicing quests."""
import gzip,json,re
from pathlib import Path
from protocol import decode,first,text,field,account_snapshot,finish_snapshot,ALLOWED_METHODS,RpcError
import objectives,traincraft,farming
from operation_log import emit
with gzip.open(Path(__file__).with_name('mod-quest-recipes.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
ALLOWED_METHODS.add(('StatModRpc','TierMod'))
SLICE=re.compile(r'Slice a Rarity (\d) Tier ([A-E]) mod to Tier ([A-E])',re.I)
def mods(initial):
 inventory=decode(first(initial,5,b''))
 return [decode(r) for r in inventory.get(13,[])]+[decode(r) for u in inventory.get(1,[]) for r in decode(u).get(21,[])]
def plans(initial,profile):
 rows=[];owned=traincraft.counts(decode(first(initial,5,b'')),5)
 candidates=[]
 for parent in objectives.overview(initial,profile['serverTime']):
  # The headline can repeat its child's text. Execute/verify the native task
  # once, rather than treating headline and child as two separate slices.
  if not any(SLICE.search(t.get('description','')) for t in parent.get('tasks',[])):candidates.append(parent)
  for task in parent.get('tasks',[]):
   if task.get('target',0)>0:
    candidates.append(dict(parent,taskId=task.get('id'),description=task.get('description',''),claimed=parent['claimed'] or task.get('claimed',False),ready=task.get('current',0)>=task['target'],target=task['target'],tasks=[]))
 for q in candidates:
  if q['claimed'] or q.get('ready'):continue
  if q.get('target',1)<=0 and not q.get('tasks'):continue
  tasks=q.get('tasks',[])
  if tasks and all(t.get('claimed') or t.get('target',0)>0 and t.get('current',0)>=t['target'] for t in tasks):continue
  match=SLICE.search(q.get('description',''))
  if not match:continue
  rarity=int(match[1]);tier=ord('F')-ord(match[2].upper());target=ord('F')-ord(match[3].upper())
  if target!=tier+1:continue
  eligible=[m for m in mods(initial) if DATA.get(text(m,2),{}).get('rarity')==rarity and first(m,5,1)==tier and first(m,4)>=15 and not first(m,11)]
  eligible.sort(key=lambda m:text(m,1))
  mod=next((m for m in eligible if str(tier) in DATA[text(m,2)]['tiers']),None)
  if not mod:rows.append(dict(id=q['id'],taskId=q.get('taskId'),activity=q['description'],blocked='No unlocked level-15 owned mod of the required rarity and tier'));continue
  recipe=DATA[text(mod,2)]['tiers'][str(tier)];materials=[];credits=0;valid=True
  for c in recipe['ingredients']:
   qty=c['minQuantity']
   if qty<=0 or qty!=c['maxQuantity']:valid=False;break
   if c['type']==7:materials.append(dict(id=c['id'],quantity=qty,owned=owned.get(c['id'],0)))
   elif c['type']==3 and c['id']=='GRIND':credits+=qty
   else:valid=False;break
  if valid:rows.append(dict(id=q['id'],taskId=q.get('taskId'),activity=q['description'],modId=text(mod,1),definition=text(mod,2),tier=tier,target=target,materials=materials,credits=credits,creditsAvailable=farming.balance(profile,1),blocked=None))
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
 if payload:raise ValueError('Mod quest completion takes no spending options')
 profile=account_snapshot(session);results=[];error=None
 for _ in range(20):
  rows=plans(session._initial,profile);materials=traincraft.counts(decode(first(session._initial,5,b'')),5)
  row=next((r for r in rows if not r['blocked'] and r['credits']<=farming.balance(profile,1) and all(materials.get(m['id'],0)>=m['quantity'] for m in r['materials'])),None)
  if not row:
   for r in rows:
    reasons=[f"{m['id']}: {m['owned']}/{m['quantity']}" for m in r.get('materials',[]) if m['owned']<m['quantity']]
    if r.get('credits',0)>r.get('creditsAvailable',0):reasons.append(f"Credits: {r['creditsAvailable']}/{r['credits']}")
    results.append(dict(activity=r['activity'],status='blocked',reason=r['blocked'] or '; '.join(reasons) or 'Required resources are unavailable'))
   break
  before_currency={c['type']:c['quantity'] for c in profile.get('currencies',[])}
  before_q={q['id']:q for q in objectives.overview(session._initial,profile['serverTime'])}
  try:
   emit('Slice mod for quest: '+row['activity']);session.rpc('StatModRpc','TierMod',field(1,row['modId']));profile=account_snapshot(session)
   after=next((m for m in mods(session._initial) if text(m,1)==row['modId']),{});after_m=traincraft.counts(decode(first(session._initial,5,b'')),5)
   valid=first(after,5,1)==row['target'] and all(materials.get(m['id'],0)-after_m.get(m['id'],0)==m['quantity'] for m in row['materials']) and all(v-farming.balance(profile,k)==(row['credits'] if k==1 else 0) for k,v in before_currency.items())
   after_q=next((q for q in objectives.overview(session._initial,profile['serverTime']) if q['id']==row['id']),{})
   before=quest_counter(before_q[row['id']],row.get('taskId'));after_count=quest_counter(after_q,row.get('taskId'))
   advanced=after_count.get('current',0)>before.get('current',0) or after_count.get('claimed',False)
   if not row.get('taskId'):
    before_tasks={t.get('id'):t.get('current',0) for t in before_q[row['id']].get('tasks',[])}
    advanced=advanced or any(t.get('current',0)>before_tasks.get(t.get('id'),0) for t in after_q.get('tasks',[]))
   results.append(dict(activity=row['activity'],status='progress verified' if valid and advanced else 'unverified',before=before.get('current',0),current=after_count.get('current'),credits=row['credits']))
   if not valid or not advanced:error='Mod slice or quest progress could not be confirmed; stopped without retrying';break
  except RpcError as e:error=f'Mod slicing rejected by server code {e.code}; stopped without retrying';break
  except Exception:error='Mod slicing could not be confirmed; stopped without retrying';break
  progress(dict(results=list(results),running=True))
 return finish_snapshot(session,profile),dict(results=results,error=error,running=False)
