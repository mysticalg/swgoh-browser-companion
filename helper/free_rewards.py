from protocol import account_snapshot,finish_snapshot
"""Cost-free reward planning from fresh account state; no paid or generic transactions."""
import gzip,json,time,uuid,importlib
from pathlib import Path
from protocol import decode,first,text,field,RpcError
import character_quests
import inbox as inbox_state
import bonus_energy
# The running helper's idle loader reloads this owner, but not inbox itself.
importlib.reload(inbox_state)
from inbox import localize,messages
from quest_requirements import claim_block
from operation_log import emit
import smart_task_failures as task_failures
# This owner is refreshed by the idle loader; update its diagnostic adapter
# before importing newly added helpers into an already running companion.
importlib.reload(task_failures)
from smart_task_failures import local_snapshot_failure
with gzip.open(Path(__file__).with_name('free-catalogue.json.gz'),'rt',encoding='utf8') as f:CATALOGUE=json.load(f)
with gzip.open(Path(__file__).with_name('episode-premium-tracks.json.gz'),'rt',encoding='utf8') as f:PREMIUM_TRACKS=json.load(f)['tracks']
for episode in CATALOGUE['episodes']:
 if episode['id'] in PREMIUM_TRACKS:episode['premiumImmediateRankRewardPreview']=PREMIUM_TRACKS[episode['id']]
EPISODE_TRACK_CATEGORIES=frozenset({'Episode free track','Episode premium track'})
CATALOGUE['challenges'].update(character_quests.CHALLENGES)
character_quests.update_episode(CATALOGUE['episodes'])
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

def store_purchase_counts(initial,now):
 purchased={text(decode(r),1):first(decode(r),2) for r in decode(first(initial,19,b'')).get(1,[])}
 pending={}
 # The native count also includes pending EA App entitlement messages for the
 # same store item. Generic receipts/gifts are not proof of this purchase.
 for raw in decode(first(initial,16,b'')).get(1,[]):
  m=decode(raw)
  if first(m,8,1)!=26 or not active(first(m,11),first(m,6),now):continue
  id=text(decode(first(m,35,b'')),1)
  if id:pending[id]=pending.get(id,0)+1
 return purchased,pending

def store_purchase_count(initial,item,now,counts=None):
 """StoreDC.GetPreviousPurchaseCountForItem1D541B0, without new purchases."""
 if item is None:return 0
 id=text(item,1);limit_id=text(item,63);purchased,pending=counts if counts is not None else store_purchase_counts(initial,now)
 return max(purchased.get(id,0),purchased.get(limit_id,0) if limit_id else 0)+pending.get(id,0)

def store_show_requirement_met(raw,initial,now=None):
 """Evaluate only account-backed native gates; unknown gates stay excluded.

 RequirementType 20/33 are inclusive player-level bounds, 112 is an active
 login calendar, 119/120 are the account's current Episode entitlements,
 141 is the native returning-status lapsed duration, and 95 is the native
 Galactic Bundle ownership flag. Type44 admits the narrow positive ROSTERALL
 branch when the exact required definition is present in owned inventory.
 Other roster pools and negative or counted roster queries remain excluded.
 These gates use held account data without an extra RPC.
 Negation is applied only after a recognized gate has been evaluated.
 """
 if not raw:return True
 requirement=decode(raw)
 if first(requirement,1,1)!=1:return False
 level=first(decode(first(initial,2,b'')),3)
 for raw_item in requirement.get(2,[]):
  item=decode(raw_item);kind=first(item,1,28);id=text(item,2);value=first(item,3)
  roster_type=first(item,6)
  if first(item,7) or (roster_type and kind!=44):return False
  if kind in (20,33) and not id:
   met=level>=value if kind==20 else level<=value
  elif kind==112 and id and value==1 and now is not None:
   calendars=[decode(r) for r in initial.get(20,[])]
   # An unverified expiry requirement cannot establish calendar activity.
   if any(text(c,9)==id and first(c,16,b'') for c in calendars):return False
   met=any(text(c,9)==id and active(first(c,3),first(c,4),now) for c in calendars)
  elif kind in (119,120) and not id and value==1:
   episode=decode(first(initial,83,b''))
   if not text(episode,1):return False
   met=bool(first(episode,4 if kind==119 else 5))
  elif kind==141 and not id:
   # RequirementType.PLAYERDAYSSINCERETURN uses Player.returning_status.
   # Missing status means the account is not a returning-player account; do
   # not guess eligibility for a calendar intended for returning players.
   returning=decode(first(decode(first(initial,2,b'')),53,b''))
   if not returning:return False
   met=first(returning,1,-1)>=value
  elif kind==95 and not id and value==1:
   # RequirementType.GALACTICBUNDLEREQUIREMENT is backed by the player's
   # galactic_bundle_purchased bool. Other targets remain conservative.
   player=decode(first(initial,2,b''))
   met=bool(first(player,44))
  elif kind==44 and id and value==1 and roster_type==99 and not first(item,5):
   # ROSTERALL includes the actual owned roster. An exact owned definition
   # proves this positive query without synthesizing loans, interpreting
   # other rarity variants, or depending on ordinary/Era roster filtering.
   # This includes the free loaned-Era calendar's Edrio THREE_STAR gate.
   if set(item)-set(range(1,8)) or any(len(v)!=1 for v in item.values()) or len(initial.get(5,[]))!=1:return False
   inventory=decode(first(initial,5,b''))
   met=any(text(unit,1) and text(unit,2)==id
           for raw_unit in inventory.get(1,[])
           if (unit:=decode(raw_unit)) and len(unit.get(1,[]))==len(unit.get(2,[]))==1)
  else:return False
  if bool(first(item,5)):met=not met
  if not met:return False
 return True

def blocked_cascading_items(initial,store,now,counts=None):
 """Native cascading renderer1D625B0 selects the first count<1 item only.

 Future FREE previews are locked behind prior paid steps. A missing item or
 unverified chain gate never authorizes skipping to a later free preview.
 """
 items={text(decode(raw),1):decode(raw) for raw in store.get(1,[])};blocked=set();counts=counts if counts is not None else store_purchase_counts(initial,now)
 for raw in store.get(21,[]):
  chain=decode(raw);order=[value.decode('utf8') for value in chain.get(2,[])];current=None
  if active(first(chain,6),first(chain,7),now) and store_show_requirement_met(first(chain,3,b''),initial,now):
   current=next((id for id in order if store_purchase_count(initial,items.get(id),now,counts)<1),None)
  blocked.update(id for id in order if id!=current)
 return blocked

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
 current_episode=character_quests.episode_id(initial)
 for id,c in progress.items():
  info=character_quests.INDEX.get(id)
  if info and not character_quests.applies(info,current_episode,now):continue
  meta=CATALOGUE['challenges'].get(id,{})
  if not meta or claim_block(initial,meta):continue
  if first(c,3)<=0 or first(c,2)<first(c,3) or first(c,4) or not active(0,first(c,5),now):continue
  saga=meta.get('type') in (6,8,9)
  title=info['name']+' - '+localize(meta.get('descKey','')) if info else localize(meta.get('nameKey','')) or id
  actions.append(action('objective:'+id,'Completed objectives',title,'SagaRpc' if saga else 'ChallengeRpc','ClaimQuestsAndHeadlines' if saga else 'ClaimChallenge',field(1,id)))
 for window in bonus_energy.windows(initial,CATALOGUE['energy'],now):
  if window['start']<=now<window['end']:
   actions.append(action(window['key'],'Bonus energy',f"{window['amount']} {window['name']} bonus energy",'PlayerRpc','ClaimEnergyReward',field(1,window['type'])))
 episode=decode(first(initial,83,b''));eid=text(episode,1);claimed=set(numbers(episode.get(3,[])));points=first(episode,2)
 definition=next((e for e in CATALOGUE['episodes'] if e['id']==eid and active(e.get('startTime',0),e.get('endTime',0),now)),None)
 if definition:
  for index,tier in enumerate(definition.get('regularImmediateRankRewardPreview',[])):
   rank=int(tier['rankStart'])
   if points>=rank and rank not in claimed:actions.append(action('episode:'+eid+':'+str(rank),'Episode free track',f'Episode free reward {index+1}','SagaRpc','ClaimEpisodeTrackReward',field(1,rank)))
  if first(episode,4)==1:
   premium_claimed=set(numbers(episode.get(6,[])))
   for index,tier in enumerate(definition.get('premiumImmediateRankRewardPreview',[])):
    rank=int(tier['rankStart'])
    if points>=rank and rank not in premium_claimed:actions.append(action('episode-premium:'+eid+':'+str(rank),'Episode premium track',f'Episode premium reward {index+1}','SagaRpc','ClaimEpisodeTrackReward',field(2,rank)))
  claimed_blocks=set(v.decode() for v in episode.get(8,[]))
  for block in definition.get('episodeQuestBlock',[])+definition.get('introQuestBlock',[])+list(character_quests.active_blocks(definition,now)):
   ids=[q['challengeId'] for q in block.get('questPreview',[])];complete=sum(bool(first(progress.get(id,{}),4)) for id in ids);needed=block.get('headlineQuestCompleteRequirement',0)
   if needed>0 and complete>=needed and block['id'] not in claimed_blocks:actions.append(action('headline:'+block['id'],'Quest headline rewards',localize(block.get('title','')),'SagaRpc','ClaimQuestsAndHeadlines',field(2,block['id'])))
 store=decode(first(initial,18,b''));cooldowns={text(decode(r),1):seconds(first(decode(r),2)) for r in initial.get(31,[])};caps={text(decode(r),1):decode(r) for r in initial.get(33,[])}
 purchase_counts=store_purchase_counts(initial,now);cascading_blocked=blocked_cascading_items(initial,store,now,purchase_counts)
 for raw in store.get(1,[]):
  item=decode(raw);id=text(item,1)
  if not id or id in cascading_blocked or not active(first(item,11),first(item,12),now) or not store_show_requirement_met(first(item,31,b''),initial,now) or first(item,33,b'') or first(item,47,b''):continue
  limit=first(item,7);purchased=store_purchase_count(initial,item,now,purchase_counts)
  if limit>0 and purchased>=limit:continue
  for raw_offer in item.get(2,[]):
   offer=decode(raw_offer);status_key=f'STORE:{id}:FREE';cap_key=text(offer,6);cap=caps.get(status_key,caps.get(cap_key,{}));used=first(cap,2) if seconds(first(cap,4))>now or not first(cap,5,1) else 0
   cap_def=CATALOGUE.get('dailyCaps',{}).get(cap_key,{})
   # FREE is a distinct non-spendable currency. Never accept other currencies at zero preview price.
   if first(offer,1,1)!=13 or first(offer,2)!=0 or any(text(offer,n) for n in (4,7,9,17)) or any(first(offer,n,0) not in (0,b'\0'*8) for n in (10,12)):continue
   if seconds(first(offer,8))>now or cooldowns.get(status_key,cooldowns.get(text(offer,5),0))>now:continue
   if used and not cap_def.get('unlimitedPurchases') and (not cap_def or used>=cap_def.get('maxActions',0)):continue
   actions.append(dict(action('store:'+id,'Free store offers',localize(text(item,15)) or id,'StoreRpc','BuyItem',field(1,id)+field(2,13)+field(5,6)+field(9,1)),purchaseCount=purchased,purchaseLimitId=text(item,63)));break
 actions.extend(raid_actions(initial))
 from conquest import free_actions
 actions.extend(free_actions(initial))
 from war import war_quotes
 for w in war_quotes(initial,now):
  if w['invalid']:continue
  for node in w['claimableChests']:actions.append(action('war:'+w['id']+':'+node,'Galactic War chests','Galactic War chest','BattleRpc','ClaimWarChest',field(1,w['id'])))
 return actions
def public_plan(initial,now):return [{k:a[k] for k in ('key','category','title')} for a in plan(initial,now)]

def loaned_era_calendar_keys(initial,now):
 """Only the current source-known free Rogue One loan-level calendar.

 Buying its native FREE offer activates day zero; the ordinary claim loop
 then consumes that newly returned calendar reward in the same Smart pass.
 Store price, ownership, time, purchase-count and calendar gates still come
 from plan(). No absent calendar is claimed speculatively.
 """
 from activities import ERAS
 era=text(decode(first(initial,84,b'')),1);definition=ERAS.get(era)
 if era!='ERA11_ROGUEONE' or not definition or not active(definition['start'],definition['end'],now):return set()
 identity='lueli_calendar_rogue_one';store='store:'+identity;prefix='calendar:'+identity+':'
 keys={a['key'] for a in plan(initial,now) if a['key']==store or a['key'].startswith(prefix)}
 if store in keys:keys.add(prefix+'0')
 return keys

def filter_unavailable(initial,profile):
 # Also used by actions.enrich after an idle reload: an already-linked Session
 # retains its original class, so its older enrich_profile method can still
 # supply declines for tiers that the current planner correctly excludes.
 if profile.get('freeUnavailable'):
  eligible={a['key'] for a in plan(initial,profile['serverTime'])}
  profile['freeUnavailable']=[a for a in profile['freeUnavailable'] if a['key'] in eligible]

def reward_inventory_reply(service,method,response):
 """Project each native claim's InventoryDelta fields for RewardTotals.

 ClaimEnergyRewardResponse field 1 is Player (including the scalar onboarding
 bool), not InventoryDelta. Daily calendars also have a separate level-up
 delta, and War chests put their deltas in field 2. The local snapshot owner
 has already applied the Player/update fields; never reinterpret them as loot.
 """
 fields={('PlayerRpc','ClaimEnergyReward'):(),
         ('PlayerRpc','ClaimDailyReward'):(1,3),
         ('BattleRpc','ClaimWarChest'):(2,)}.get((service,method),(1,))
 return {1:[raw for tag in fields for raw in response.get(tag,[])]}

def claim_all_free(session,categories=None,enrich_result=True,keys=None):
 import bonus_energy_watcher
 if not hasattr(session,'_free_declined'):session._free_declined={}
 from rewards import RewardTotals
 results=[];seen=set();failure=None;profile=account_snapshot(session);totals=RewardTotals(u['definition'] for u in profile.get('roster',[]));refreshes=0;requests=0
 for _ in range(100):
  available=[a for a in plan(session._initial,profile['serverTime']) if (categories is None or a['category'] in categories) and (keys is None or a['key'] in keys) and a['key'] not in seen and session._free_declined.get(a['key'],{}).get('until',0)<=profile['serverTime']]
  if getattr(session,'_smart_snapshot',None) is not None:
   available=inbox_state.cap_automatic_mail(session._initial,profile['serverTime'],available)
  if not available:break
  saga=('SagaRpc','ClaimQuestsAndHeadlines')
  if (available[0]['service'],available[0]['method'])==saga:
   batch=[x for x in available if (x['service'],x['method'])==saga][:50]
   groups=[batch]
  else:
   # Ordinary claim APIs have singular IDs. Send each distinct ready claim
   # once, without a full snapshot between requests, then verify together.
   batch=[x for x in available if (x['service'],x['method'])!=saga][:20]
   groups=[[x] for x in batch]
  before_initial=session._initial;claim_batch_id=uuid.uuid4().hex;completed=[];declined=[];local_failure={};combined=RewardTotals(u['definition'] for u in profile.get('roster',[]))
  emit(f'Claim batch: {len(batch)} ready rewards · account check after the batch')
  for group in groups:
   a=group[0];seen.update(x['key'] for x in group);emit('Claim: '+a['title'])
   received=False;energy_reserved=False
   try:
    energy_reserved=bonus_energy_watcher.begin_claim(session,a)
    if energy_reserved is False:
     failure='This bonus energy window has a saved claim attempt. Refresh the account to confirm it; no duplicate claim was sent.'
     results.append(dict(title=a['title'],category=a['category'],status='unverified',reason=failure));break
    requests+=1;response=session.rpc(a['service'],a['method'],b''.join(x['payload'] for x in group))
    received=True
    if energy_reserved:bonus_energy_watcher.claim_result(session,a,'accepted')
    receipt=reward_inventory_reply(a['service'],a['method'],response)
    single=RewardTotals(u['definition'] for u in profile.get('roster',[]));single.receive(receipt);combined.receive(receipt);totals.receive(receipt)
    completed.append((group,response,single))
    local_failure=local_snapshot_failure(session)
    if local_failure:
     failure=local_failure['reason']+'; stopped without retrying. The final account update will reconcile the accepted claim.'
     emit(local_failure.get('request',a['service']+'.'+a['method'])+': reply-processing failed: '+local_failure['reason']+'; stopped without retrying','warning')
     # The receipt is retained above. Do not submit the next ready reward
     # merely to discover that the accepted reply invalidated local state.
     observer=getattr(session,'_smart_task_failure_run',None)
     if observer is not None:observer.observe(totals.snapshot())
     break
   except RpcError as e:
    if energy_reserved:bonus_energy_watcher.claim_result(session,a,'rejected',e.code)
    declined.extend((claim,e.code) for claim in group)
    emit(a['title']+f': server declined (code {e.code})','warning')
    if e.code in (4,5,6,11,12,50,51):
     failure='The game session needs attention. Refresh or reconnect before continuing.';break
   except Exception as error:
    if energy_reserved:bonus_energy_watcher.claim_result(session,a,'uncertain')
    failure='A request could not be confirmed. Processing stopped without retrying. Refresh the account before another batch.'
    request=a['service']+'.'+a['method'];phase='reply-processing' if received else 'mutation-submission'
    emit(request+': '+phase+' failed ('+type(error).__name__+'); stopped without retrying','warning')
    results.extend(dict(title=claim['title'],category=claim['category'],status='unverified',reason=failure,request=request,requestPhase=phase,errorType=type(error).__name__) for claim in group)
    break
  try:
   if local_failure:raise RuntimeError(local_failure['reason'])
   profile=account_snapshot(session);refreshes+=1
  except Exception:
   failure=failure or 'The claim batch could not be checked. Processing stopped without retrying.'
   for group,_,single in completed:
    for index,claim in enumerate(group):results.append(dict(title=claim['title'],category=claim['category'],status='unverified',rewards=single.snapshot()['rewards'] if index==0 else [],**local_failure))
   break
  still_ready={x['key'] for x in plan(session._initial,profile['serverTime'])}
  def verified(claim,response):
   if claim['method']=='ClaimEnergyReward':return bonus_energy.confirmed(session._initial,claim['key'])
   if claim['method']!='BuyItem':return claim['key'] not in still_ready
   granted=any(bool(first(decode(delta),1,b'')) for delta in response.get(1,[]))
   id=text(decode(claim['payload']),1)
   item=next((decode(r) for r in decode(first(session._initial,18,b'')).get(1,[]) if text(decode(r),1)==id),{1:[id.encode()],63:[claim.get('purchaseLimitId','').encode()]})
   return granted or store_purchase_count(session._initial,item,profile['serverTime'])>claim.get('purchaseCount',0)
  fallback=bool(completed) and bool(combined.unknown) and not combined.rows and all(verified(claim,response) for group,response,_ in completed for claim in group)
  if fallback:
   combined.receive_inventory_delta(before_initial,session._initial)
   for reward in combined.snapshot()['rewards']:totals.add(reward['category'],reward['id'],reward['name'],reward['quantity'],reward.get('bonus',0))
  fallback_assigned=False
  for group,response,single in completed:
   for index,claim in enumerate(group):
    confirmed=verified(claim,response);rewards=single.snapshot()['rewards'] if index==0 else []
    row=dict(title=claim['title'],category=claim['category'],status='claimed' if confirmed else 'unverified',rewards=rewards)
    if fallback and not fallback_assigned:
     row['rewards']=combined.snapshot()['rewards'];fallback_assigned=True
     row['rewardSource']='Verified inventory increase after claim' if len(completed)==1 and len(group)==1 else 'Combined verified inventory increase after claim batch'
    elif len(group)>1 and index==0:row['rewardSource']=f'Combined native receipt for {len(group)} quest/headline claims'
    if claim['key'].startswith('objective:'):row['questId']=claim['key'].removeprefix('objective:')
    if confirmed and row['rewards']:
     import telemetry_history
     telemetry_history.record_grants(profile.get('allyCode'),claim_batch_id+':'+str(len(results)),row['rewards'],revision=profile.get('snapshotRevision'))
    results.append(row);emit(claim['title']+(': claim verified' if confirmed else ': claim not yet verified'),'success' if confirmed else 'warning')
  for claim,code in declined:
   if code==9 and claim['method']=='BuyItem' and claim['key'] not in still_ready:
    results.append(dict(title=claim['title'],category=claim['category'],status='skipped',reason='Offer is no longer free or unlocked'));continue
   results.append(dict(title=claim['title'],category=claim['category'],status='not-claimed',code=code))
   if code==9:session._free_declined[claim['key']]=dict(key=claim['key'],title=claim['title'],category=claim['category'],code=code,until=profile['serverTime']+900)
  emit(f'Claim batch checked · {sum(len(group) for group,_,_ in completed)} claims · one account refresh','success' if not failure else 'warning')
  if failure:break
 if enrich_result:profile=finish_snapshot(session,profile)
 return profile,dict(claimed=sum(r['status']=='claimed' for r in results),results=results,error=failure,remaining=len(profile.get('freeClaims',[])),verificationRefreshes=refreshes,claimRequests=requests,**totals.snapshot())
