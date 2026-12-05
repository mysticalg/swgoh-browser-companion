from protocol import account_snapshot,finish_snapshot
"""Cost-free reward planning from fresh account state; no paid or generic transactions."""
import gzip,json,time
from pathlib import Path
from protocol import decode,first,text,field,RpcError
from inbox import localize,messages
from quest_requirements import claim_block
from operation_log import emit
with gzip.open(Path(__file__).with_name('free-catalogue.json.gz'),'rt',encoding='utf8') as f:CATALOGUE=json.load(f)
def seconds(value):return int(value)/1000 if int(value)>10**12 else int(value)
def active(start,end,now):return (not start or seconds(start)<=now) and (not end or seconds(end)>now)
def numbers(values):
 out=[]
 for value in values:
  if isinstance(value,int):out.append(value);continue
  n=shift=0
  for byte in value:
   n|=(byte&127)<<shift
   if byte<128:out.append(n);n=shift=0
   else:shift+=7
 return out
def action(key,category,title,service,method,payload):return dict(key=key,category=category,title=title,service=service,method=method,payload=payload)

def raid_actions(initial):
 actions=[];player_id=text(initial,1)
 if not player_id:return actions
 for raw in decode(first(initial,40,b'')).get(4,[]):
  raid=decode(raw);raid_id=text(raid,1)
  member=next((decode(r) for r in raid.get(23,[]) if text(decode(r),1)==player_id),None)
  if not raid_id or not member:continue
  score=first(member,2);claimed=set(numbers(raid.get(30,[])))
  # The native eligibility check compares personal contribution against RankStart.
  # RankStart itself is the claim identifier, rather than the array position.
  for raw_reward in decode(first(raid,31,b'')).get(2,[]):
   reward=decode(raw_reward);rank=first(reward,1)
   if rank<=0 or score<rank or rank in claimed or not (reward.get(3) or reward.get(4)):continue
   key='raid:'+raid_id+':'+text(raid,11)+':'+str(rank)
   actions.append(action(key,'Raid personal rewards',f'{raid_id}: {rank:,} personal points','GuildRpc','ClaimImmediateReward',field(1,raid_id)+field(2,rank)))
 return actions

def plan(initial,now):
 actions=[];player=decode(first(initial,2,b''));progress={text(decode(r),1):decode(r) for r in initial.get(21,[])}
 for m in messages(initial,now):
  if m['claimable']:actions.append(action('inbox:'+m['id'],'Inbox',m['subject'],'PlayerRpc','UpdateInbox',field(1,m['id'])+field(2,0)+field(4,m['type'])))
 for raw in initial.get(20,[]):
  c=decode(raw);id=text(c,9);index=first(c,5)
  if not first(c,8) and active(first(c,3),first(c,4),now) and id and len(c.get(7,[]))>index>=0 and not first(c,16,b''):
   actions.append(action('calendar:'+id+':'+str(index),'Daily calendars',localize(text(c,1)) or id,'PlayerRpc','ClaimDailyReward',field(1,index)+field(2,id)))
 for id,c in progress.items():
  meta=CATALOGUE['challenges'].get(id,{})
  if not meta or claim_block(initial,meta):continue
  if first(c,3)<=0 or first(c,2)<first(c,3) or first(c,4) or not active(0,first(c,5),now):continue
  saga=meta.get('type') in (6,8,9)
  actions.append(action('objective:'+id,'Completed objectives',localize(meta.get('nameKey','')) or id,'SagaRpc' if saga else 'ChallengeRpc','ClaimQuestsAndHeadlines' if saga else 'ClaimChallenge',field(1,id)))
 # The game's bonus-energy schedule uses the account timezone and last-claim timestamp.
 offset=first(player,23);offset=(offset>>1)^-(offset&1);local_now=now+offset*60;day=int(local_now//86400)*86400-offset*60
 last={first(decode(r),1,1):first(decode(r),2) for r in player.get(34,[])}
 owned_energy={first(decode(r),1,1) for r in player.get(4,[])}
 for definition in CATALOGUE['energy']:
  kind=definition['energyType']
  if kind not in owned_energy or definition.get('showRequirement'):continue
  for instance in definition.get('instance',[]):
   if instance.get('type')!=1:continue
   start=day+instance['start']*3600;end=start+instance['duration']*3600
   if start<=now<end and seconds(last.get(kind,0))<start:
    actions.append(action('energy:'+str(kind)+':'+str(int(start)),'Bonus energy',f"{instance['amount']} bonus energy (type {kind})",'PlayerRpc','ClaimEnergyReward',field(1,kind)));break
 episode=decode(first(initial,83,b''));eid=text(episode,1);claimed=set(numbers(episode.get(3,[])));points=first(episode,2)
 definition=next((e for e in CATALOGUE['episodes'] if e['id']==eid and active(e.get('startTime',0),e.get('endTime',0),now)),None)
 if definition:
  for index,tier in enumerate(definition.get('regularImmediateRankRewardPreview',[])):
   rank=int(tier['rankStart'])
   if points>=rank and rank not in claimed:actions.append(action('episode:'+eid+':'+str(rank),'Episode free track',f'Episode free reward {index+1}','SagaRpc','ClaimEpisodeTrackReward',field(1,rank)))
  claimed_blocks=set(v.decode() for v in episode.get(8,[]))
  for block in definition.get('episodeQuestBlock',[])+definition.get('introQuestBlock',[]):
   ids=[q['challengeId'] for q in block.get('questPreview',[])];complete=sum(bool(first(progress.get(id,{}),4)) for id in ids);needed=block.get('headlineQuestCompleteRequirement',0)
   if needed>0 and complete>=needed and block['id'] not in claimed_blocks:actions.append(action('headline:'+block['id'],'Quest headline rewards',localize(block.get('title','')),'SagaRpc','ClaimQuestsAndHeadlines',field(2,block['id'])))
 store=decode(first(initial,18,b''));cooldowns={text(decode(r),1):seconds(first(decode(r),2)) for r in initial.get(31,[])};caps={text(decode(r),1):decode(r) for r in initial.get(33,[])}
 purchased={text(decode(r),1):first(decode(r),2) for r in decode(first(initial,19,b'')).get(1,[])}
 for raw in store.get(1,[]):
  item=decode(raw);id=text(item,1)
  if not id or not active(first(item,11),first(item,12),now) or first(item,31,b'') or first(item,33,b'') or first(item,47,b''):continue
  limit=first(item,7);purchase_key=text(item,63) or id
  if limit>0 and purchased.get(purchase_key,0)>=limit:continue
  for raw_offer in item.get(2,[]):
   offer=decode(raw_offer);status_key=f'STORE:{id}:FREE';cap_key=text(offer,6);cap=caps.get(status_key,caps.get(cap_key,{}));used=first(cap,2) if seconds(first(cap,4))>now or not first(cap,5,1) else 0
   cap_def=CATALOGUE.get('dailyCaps',{}).get(cap_key,{})
   # FREE is a distinct non-spendable currency. Never accept other currencies at zero preview price.
   if first(offer,1,1)!=13 or first(offer,2)!=0 or any(text(offer,n) for n in (4,7,9,17)) or any(first(offer,n,0) not in (0,b'\0'*8) for n in (10,12)):continue
   if seconds(first(offer,8))>now or cooldowns.get(status_key,cooldowns.get(text(offer,5),0))>now:continue
   if used and not cap_def.get('unlimitedPurchases') and (not cap_def or used>=cap_def.get('maxActions',0)):continue
   actions.append(action('store:'+id,'Free store offers',localize(text(item,15)) or id,'StoreRpc','BuyItem',field(1,id)+field(2,13)+field(5,6)+field(9,1)));break
 actions.extend(raid_actions(initial))
 from conquest import free_actions
 actions.extend(free_actions(initial))
 from war import war_quotes
 for w in war_quotes(initial,now):
  if w['invalid']:continue
  for node in w['claimableChests']:actions.append(action('war:'+w['id']+':'+node,'Galactic War chests','Galactic War chest','BattleRpc','ClaimWarChest',field(1,w['id'])))
 return actions
def public_plan(initial,now):return [{k:a[k] for k in ('key','category','title')} for a in plan(initial,now)]
def claim_all_free(session,categories=None,enrich_result=True):
 if not hasattr(session,'_free_declined'):session._free_declined={}
 results=[];seen=set();failure=None;profile=account_snapshot(session)
 for _ in range(100):
  available=[a for a in plan(session._initial,profile['serverTime']) if (categories is None or a['category'] in categories) and a['key'] not in seen and session._free_declined.get(a['key'],{}).get('until',0)<=profile['serverTime']]
  if not available:break
  a=available[0];seen.add(a['key'])
  emit('Claim: '+a['title'])
  try:
   response=session.rpc(a['service'],a['method'],a['payload']);profile=account_snapshot(session)
   granted=a['method']=='BuyItem' and any(bool(first(decode(delta),1,b'')) for delta in response.get(1,[]))
   verified=granted or a['key'] not in {x['key'] for x in plan(session._initial,profile['serverTime'])}
   results.append(dict(title=a['title'],category=a['category'],status='claimed' if verified else 'unverified'))
   emit(a['title']+(': claim verified' if verified else ': claim not yet verified'),'success' if verified else 'warning')
  except RpcError as e:
   emit(a['title']+f': server declined (code {e.code})','warning')
   results.append(dict(title=a['title'],category=a['category'],status='not-claimed',code=e.code))
   if e.code==9:session._free_declined[a['key']]=dict(key=a['key'],title=a['title'],category=a['category'],code=e.code,until=profile['serverTime']+900)
   if e.code in (4,5,6,11,12,50,51):failure='The game session needs attention. Refresh or reconnect before continuing.';break
   profile=account_snapshot(session)
  except Exception:
   failure='A request could not be confirmed. Processing stopped without retrying. Refresh the account before another batch.';break
 if enrich_result:profile=finish_snapshot(session,profile)
 return profile,dict(claimed=sum(r['status']=='claimed' for r in results),results=results,error=failure,remaining=len(profile.get('freeClaims',[])))
