import refill_policy
"""Conquest entry and forward progression using installed map connections and fresh status."""
import gzip,json,re
from pathlib import Path
from protocol import decode,first,text,field,RpcError,ALLOWED_METHODS
from free_rewards import active,seconds,numbers,action
from inbox import localize
from events import event_squad
from rewards import RewardTotals
from farming import refill_quote,balance
with gzip.open(Path(__file__).with_name('conquest-catalogue.json.gz'),'rt',encoding='utf8') as f:DATA=json.load(f)
with gzip.open(Path(__file__).with_name('conquest-paths.json.gz'),'rt',encoding='utf8') as f:PATHS=json.load(f)
ALLOWED_METHODS.update({('ConquestRpc',method) for method in ('JoinConquest','GetConquestStatus','GetConquestDynamicPreview','SelectArtifact','SelectMerchantNode','ClaimImmediateReward')})
DIFFICULTY={8:'I_DIFF',9:'II_DIFF',10:'III_DIFF',11:'IV_DIFF',12:'V_DIFF',13:'VI_DIFF'}
TYPES={1:'Battle',2:'Data disk',3:'Merchant',4:'Start',5:'Boss',6:'Bonus battle'}

def status(initial):return decode(first(initial,71,b''))
def number(id):
 match=re.search(r'\d+',id);return int(match[0]) if match else -1
def compiled(definition,difficulty,sector,node=None):return f'CONQUEST:{definition}:{DIFFICULTY[difficulty]}:{sector}'+(':'+node if node else '')
def identifier(definition,difficulty,sector,node):return field(1,'CONQUEST')+field(2,definition)+field(3,sector)+field(4,difficulty)+field(5,node)

def free_actions(initial):
 c=status(initial);definition=text(c,8);difficulty=first(c,7);d=DATA['definitions'].get(definition,{}).get('difficulties',{}).get(str(difficulty),{})
 combat={(s['id'],n['id']) for s in d.get('sectors',[]) for n in s['nodes'] if n['type'] in (1,5)}
 # Battle stars are a proven lower bound; do not guess unverified feat points.
 points=sum(max(0,first(decode(r),1)-4) for r in c.get(11,[]) if (text(decode(r),3),text(decode(r),2)) in combat)
 claimed=set(numbers(c.get(18,[])));rows=[]
 for reward in d.get('rewards',[]):
  rank=int(reward['rankStart'])
  if 0<rank<=points and rank not in claimed:rows.append(action('conquest:'+text(c,6)+':'+str(rank),'Conquest free rewards',f'Conquest reward at {rank} keycards','ConquestRpc','ClaimImmediateReward',field(2,rank)))
 return rows

def overview(initial):
 c=status(initial);definition=text(c,8);difficulty=first(c,7);metadata=DATA['definitions'].get(definition,{}).get('difficulties',{}).get(str(difficulty),{})
 completed={(text(decode(r),3),text(decode(r),2)):first(decode(r),1,1) for r in c.get(11,[])}
 sectors=sorted(metadata.get('sectors',[]),key=lambda s:number(s['id']));frontier=[];reason=None
 current=next((s for s in reversed(sectors) if any(sec==s['id'] and progress>=4 for (sec,node),progress in completed.items())),None)
 if current:
  graph=PATHS.get(current.get('prefab'));known={n['id']:n for n in current['nodes']};done={node for (sec,node),p in completed.items() if sec==current['id'] and p>=4}
  if graph is None:reason='This map layout is not supported yet'
  else:
   column=max(map(number,done));latest={n for n in done if number(n)==column}
   reachable={n for previous in latest for n in graph.get(previous,{}).get('next',[])}
   excluded={n for previous in done for n in graph.get(previous,{}).get('exclude',[])}
   for node in sorted(reachable):
    meta=known.get(node)
    if not meta or node in done or node in excluded or set(graph.get(node,{}).get('exclude',[]))&done:continue
    mission=DATA['missions'].get(meta.get('conquestMissionId'),{});costs=mission.get('cost',[]);energy=None
    if len(costs)==1:
     cost=costs[0]
     if cost.get('type')==8 and cost.get('id')=='CONQUEST' and cost.get('minQuantity',0)>0 and cost.get('minQuantity')==cost.get('maxQuantity'):energy=cost['minQuantity']
    frontier.append(dict(id=compiled(definition,difficulty,current['id'],node),sector=current['id'],node=node,type=meta['type'],label=TYPES.get(meta['type'],'Unknown node'),energy=energy,requirement=meta.get('unlockRequirementId','')))
   if not frontier:reason='No forward node is available in the supported map layout'
 return dict(joined=bool(text(c,6)),event=text(c,6),definition=definition,difficulty=difficulty,difficultyName={8:'Easy',9:'Normal',10:'Hard'}.get(difficulty,''),completedBattles=sum(p>=4 and n not in ('N0A',) and next((x.get('type') for s in sectors if s['id']==sec for x in s['nodes'] if x['id']==n),0) in (1,5,6) for (sec,n),p in completed.items()),completedNodes=sum(p>=4 for p in completed.values()),disks=len(c.get(9,[]))+len(c.get(10,[])),frontier=frontier,reason=reason)

def entry_options(session,profile):
 events=session.rpc('BattleRpc','GetEvents');player=decode(first(session._initial,2,b''));rows=[]
 for raw in events.get(1,[]):
  event=decode(raw);definition=text(event,37) or text(event,1);metadata=DATA['definitions'].get(definition)
  if not metadata:continue
  for raw_instance in event.get(10,[]):
   instance=decode(raw_instance)
   if not active(first(instance,2),first(instance,3),profile['serverTime']):continue
   difficulties=[];lowest=min(map(int,metadata['difficulties']))
   for id,d in sorted(metadata['difficulties'].items(),key=lambda x:int(x[0])):
    id=int(id);gp=profile.get('highestGalacticPower',0);unlocked=id==lowest or id<=max(first(player,47),first(player,48))
    reason='Complete the previous difficulty first' if not unlocked else f"Requires {d['minGp']:,} GP" if gp<d['minGp'] else 'Locked by the game' if first(event,12)!=2 else None
    difficulties.append(dict(id=id,name=localize(d['name']),minGp=d['minGp'],recommendedGp=d['recommendedGp'],available=reason is None,reason=reason))
   rows.append(dict(event=text(event,1)+':'+text(instance,1),definition=definition,endsAt=seconds(first(instance,3)),difficulties=difficulties))
 return rows

def refresh_previews(session,quote):
 for sector in sorted({r['sector'] for r in quote['frontier']}):
  rows=[r for r in quote['frontier'] if r['sector']==sector]
  session.rpc('ConquestRpc','GetConquestDynamicPreview',field(1,compiled(quote['definition'],quote['difficulty'],sector))+b''.join(field(2,r['node']) for r in rows))
 previews=getattr(session,'_conquest_previews',{})
 for row in quote['frontier']:
  node=previews.get(row['id'],{})
  row['choices']=[dict(index=i,id=text(decode(raw),1),name=text(decode(raw),1).removeprefix('artifact_').replace('_',' ')) for i,raw in enumerate(node.get(4,[]))]
 return quote

def squad(session,quote,row):
 d=DATA['definitions'][quote['definition']]['difficulties'][str(quote['difficulty'])]
 node=next(n for sector in d['sectors'] if sector['id']==row['sector'] for n in sector['nodes'] if n['id']==row['node'])
 battle=DATA['missions'].get(node.get('conquestMissionId'),{}).get('battle',{})
 if not battle:return None
 # Exhausted characters cannot be submitted again. Stamina costs are server enforced.
 initial=dict(session._initial);inventory=decode(first(initial,5,b''));stamina={text(decode(s),1):first(decode(s),2) for s in status(initial).get(14,[])}
 units=[raw for raw in inventory.get(1,[]) if stamina.get(text(decode(raw),1),stamina.get(text(decode(raw),2).split(':')[0],100))>=10]
 initial[5]=[b''.join(field(k,v) for k,values in inventory.items() for v in (units if k==1 else values))]
 return event_squad(initial,dict(combat=battle.get('combatType'),requirements=[battle.get('entryCategoryAllowed',{})]),58)

def execute(session,payload,progress,mode):
 profile=session.account();results=[];totals=RewardTotals();error=None;spent=0;refills=0;budget=0;stop_reason=None
 if mode=='join':
  if set(payload)!={'event','difficulty'} or type(payload['difficulty'])!=int:raise ValueError('Choose an event and difficulty')
  if overview(session._initial)['joined']:raise ValueError('This account has already selected a Conquest difficulty')
  entry=next((e for e in entry_options(session,profile) if e['event']==payload['event']),None)
  choice=next((d for d in entry['difficulties'] if d['id']==payload['difficulty'] and d['available']),None) if entry else None
  if not choice:raise ValueError('This Conquest difficulty is unavailable')
  session.rpc('ConquestRpc','JoinConquest',field(1,choice['id'])+field(2,entry['event']));profile=session.account();q=overview(session._initial)
  verified=q['event']==entry['event'] and q['difficulty']==choice['id'];results.append(dict(activity='Join Conquest',status='completed' if verified else 'unverified'))
  if not verified:error='Conquest entry could not be confirmed'
 elif mode in ('scan','claim'):
  if payload:raise ValueError('Scan does not accept options')
 elif mode in ('step','run'):
  if set(payload)-{'nodeId','choice','maxBattles','crystalLimit'}:raise ValueError('Unknown Conquest option')
  budget=refill_policy.limit(payload.get('crystalLimit',refill_policy.AUTO))
  maximum=payload.get('maxBattles',1 if mode=='step' else 500)
  if type(maximum)!=int or not 1<=maximum<=500:raise ValueError('Choose 1–500 battles')
  if mode=='run' and not overview(session._initial)['joined']:
   entry=next((e for e in entry_options(session,profile) if any(d['id']==8 and d['available'] for d in e['difficulties'])),None)
   if not entry:raise ValueError('No active Easy Conquest is available to join')
   session.rpc('ConquestRpc','JoinConquest',field(1,8)+field(2,entry['event']));profile=session.account()
   if overview(session._initial)['event']!=entry['event']:raise RuntimeError('Conquest entry could not be confirmed')
   results.append(dict(activity='Join Easy Conquest',status='completed'))
  battles=0
  for _ in range(2000):
   q=overview(session._initial)
   if not q['joined']:raise ValueError('Join Conquest first')
   row=next((r for r in q['frontier'] if r['id']==payload.get('nodeId')),None) if mode=='step' else next(iter(q['frontier']),None)
   if not row:break
   if row['requirement']:error='This node has an entry requirement that is not supported yet';break
   before=q['completedNodes'];activity=row['sector']+' '+row['node']
   try:
    if row['type'] in (1,5,6):
     if battles>=maximum:break
     energy=next((e['current'] for e in profile.get('energy',[]) if e['type']==7),0)
     team=squad(session,q,row)
     if not team:error='No eligible squad with sufficient stamina';break
     if row['energy'] is None:error='The Conquest energy cost is not supported';break
     if energy<row['energy']:
      quote=refill_quote(session._initial,7,profile['serverTime'])
      if not quote or not refill_policy.within(budget,spent,quote['price']) or quote['price']>balance(profile,2):
       error='Not enough available Conquest energy';stop_reason=f"Next refill costs {quote['price']} crystals; {max(0,budget-spent) if budget!=refill_policy.AUTO else 'daily 50-only policy'} remain in this run's limit." if quote else 'No verified Conquest refill is available.';break
      before_crystals=balance(profile,2)
      refill_policy.purchase(session,7);profile=session.account();debit=before_crystals-balance(profile,2);spent+=max(0,debit);refills+=1
      after_energy=next((e['current'] for e in profile.get('energy',[]) if e['type']==7),0)
      if debit!=quote['price'] or after_energy<=energy:error='Conquest refill cost or energy did not match the quote; stopped without retrying';break
      results.append(dict(activity='Conquest energy refill',status='purchased',crystals=debit))
     from battles import enter_and_report_win
     event,instance=q['event'].split(':',1)
     start=field(1,identifier(q['definition'],q['difficulty'],row['sector'],row['node']))+field(4,team)+field(5,event)+field(6,instance)+field(7,10)
     profile,response=enter_and_report_win(session,start,10);totals.receive(response);battles+=1
    elif row['type']==2:
     refresh_previews(session,q);row=next(r for r in q['frontier'] if r['id']==row['id']);choices=row.get('choices',[]);index=payload.get('choice',0)
     if type(index)!=int or not any(c['index']==index for c in choices):error='No verified data-disk choice is available';break
     session.rpc('ConquestRpc','SelectArtifact',field(1,row['id'])+field(2,index));profile=session.account();activity+=' data disk'
    elif row['type']==3:
     session.rpc('ConquestRpc','SelectMerchantNode',field(1,row['id']));profile=session.account();activity+=' merchant visit'
    else:error='This node type is not supported yet';break
    c=status(session._initial);verified=any(text(decode(n),3)==row['sector'] and text(decode(n),2)==row['node'] and first(decode(n),1)>=4 for n in c.get(11,[]))
    results.append(dict(activity=activity,status='completed' if verified else 'unverified'))
    if not verified or overview(session._initial)['completedNodes']<=before:error='Node progress was not confirmed; stopped without retrying';break
   except RpcError as failure:error=f'Conquest request rejected by the server (code {failure.code})';break
   except Exception:error='Conquest progress could not be confirmed; stopped without retrying';break
   progress(dict(results=list(results),crystalsSpent=spent,crystalLimit=budget,refills=refills,running=True,**totals.snapshot()))
   if mode=='step':break
 else:raise ValueError('Unknown Conquest activity')
 if mode in ('run','step','claim') and (not error or error=='Not enough available Conquest energy'):
  for _ in range(30):
   claims=free_actions(session._initial)
   if not claims:break
   claim=claims[0]
   try:
    response=session.rpc(claim['service'],claim['method'],claim['payload']);totals.receive(response);profile=session.account()
    verified=claim['key'] not in {a['key'] for a in free_actions(session._initial)}
    results.append(dict(activity=claim['title'],status='claimed' if verified else 'unverified'))
    if not verified:error='Conquest reward could not be confirmed';break
   except RpcError as failure:error=f'Conquest reward rejected by the server (code {failure.code})';break
   except Exception:error='Conquest reward could not be confirmed; stopped without retrying';break
 q=overview(session._initial)
 if q['joined']:
  try:q=refresh_previews(session,q)
  except Exception:error=error or 'The next-node preview could not be loaded. Scan before continuing.'
 entries=entry_options(session,profile) if not q['joined'] else []
 return profile,dict(results=results,quote=q,entries=entries,crystalsSpent=spent,crystalLimit=budget,refills=refills,stopReason=stop_reason,running=False,error=error,**totals.snapshot())
