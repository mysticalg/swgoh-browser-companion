import refill_policy
"""Three-star campaign progression, using current server unlocks and an explicit refill budget."""
import copy,gzip,hashlib,json,os,threading,time,uuid
from pathlib import Path
from protocol import decode,first,text,field,RpcError,account_snapshot,finish_snapshot,native_session
from activities import MISSIONS,mission_key,ENERGY_IDS
from events import event_squad,entry_limit,legacy_entry
from farming import refill_quote,balance,energy,mission_energy_bonus as level_energy_bonus
from rewards import RewardTotals
from battles import enter_and_report_win,win_payload
from operation_log import emit
import job_control,energy_refills,receipt_state,inbox,combat_checkpoints
with gzip.open(Path(__file__).with_name('campaign-entry.json.gz'),'rt',encoding='utf8') as f:ENTRY=json.load(f)
LEVEL_MISSION_CAMPAIGNS={'C01L','C01D','C01H','C01SP','C01MB'}
PLAYER_LEVEL_CAP=85
STARTER_REPLAY_LEVEL=6
_REPLAY_LOCK=globals().get('_REPLAY_LOCK') or threading.RLock()
CAMPAIGN_LABELS={'C01L':'Light Side','C01D':'Dark Side','C01H':'Cantina','C01SP':'Fleet','C01MB':'Mod Battles'}

def _capture_enemy_composition(session,mission_id,campaign,squad):
 """Use only the enemy encounter rows from this exact mission entry."""
 from campaign_enemies import capture
 return capture(session,mission_id,campaign,squad,getattr(session,'_last_battle_start_data',b''))

def star_totals(initial):
 """Count native saved ratings against the complete pinned mission catalogue."""
 ratings={}
 for raw in initial.get(62,[]):
  status=decode(raw);key=mission_key(decode(first(status,1,b'')))
  ratings[key]=max(ratings.get(key,0),first(status,2,1))
 totals={}
 for key,mission in MISSIONS.items():
  mode=mission['campaign'];difficulty=mission['difficulty']
  if mode not in LEVEL_MISSION_CAMPAIGNS:continue
  row=totals.setdefault((mode,difficulty),dict(campaign=mode,difficulty=difficulty,name=CAMPAIGN_LABELS[mode],threeStars=0,total=0))
  row['total']+=1;row['threeStars']+=int(ratings.get(key)==7)
 return [dict(row,percent=round(100*row['threeStars']/row['total'],1)) for _,row in sorted(totals.items())]

def locked_scopes(initial):
 """Native parent states also gate a mission whose own state says unlocked."""
 scopes={}
 for raw in initial.get(62,[]):
  status=decode(raw);ident=decode(first(status,1,b''))
  if text(ident,5):continue
  key=(text(ident,1),text(ident,2),text(ident,3),first(ident,4,0))
  if key[0]:scopes[key]=first(status,2,1)
 return [scope for scope,state in scopes.items() if state in (1,2)]

def scope_lock(mission,scopes):
 values=(mission['campaign'],mission['map'],mission['node'],mission['difficulty'])
 for scope in scopes:
  if all(not value or value==actual for value,actual in zip(scope,values)):
   kind='node' if scope[2] else 'difficulty' if scope[3] else 'map' if scope[1] else 'mode'
   return f'Campaign {kind} is locked or hidden in the saved server state'
 return None

def scan(session,payload,progress):
 """Read saved native stars/unlocks and explain selection; never starts a battle."""
 if payload:raise ValueError('Campaign scan takes no spending options')
 profile=account_snapshot(session);candidates={r['id']:r for r in options(session,profile)};groups={};missions=[]
 for raw in session._initial.get(62,[]):
  status=decode(raw);id=mission_key(decode(first(status,1,b'')));mission=MISSIONS.get(id)
  if not mission or mission['campaign'] not in LEVEL_MISSION_CAMPAIGNS:continue
  state=first(status,2,1);key=(mission['campaign'],mission['difficulty']);row=groups.setdefault(key,dict(campaign=key[0],difficulty=key[1],hidden=0,locked=0,incomplete=0,threeStars=0,simOverrides=0))
  row['hidden' if state==1 else 'locked' if state==2 else 'threeStars' if state==7 else 'incomplete']+=1
  override=bool(first(status,4));row['simOverrides']+=int(override)
  if 3<=state<7:
   option=candidates.get(id);reason=option.get('reason') if option else 'Native entry requirements are not supported for this mission'
   missions.append(dict(id=id,name=__import__('inbox').localize(mission['nameKey']),progress=state,stars=state-4 if state in (5,6,7) else 0,simOverride=override,reason=reason,energyType=option.get('energyType') if option else None,cost=option.get('cost') if option else None))
 return finish_snapshot(session,profile),dict(results=[],accountId=str(profile.get('allyCode') or ''),checkedAt=time.time(),campaigns=sorted(groups.values(),key=lambda r:(r['campaign'],r['difficulty'])),incompleteMissions=missions,missions=mission_browser(session._initial,profile),running=False)

def mission_browser(initial,profile):
 """All story nodes, with current saved eligibility for the official SIM path."""
 from farming import nodes
 sim_nodes={r['id']:r for r in nodes(initial,profile)}
 saved={}
 for raw in initial.get(62,[]):
  status=decode(raw);key=mission_key(decode(first(status,1,b'')))
  if key not in saved or first(status,2,1)>first(saved[key],2,1):saved[key]=status
 scopes=locked_scopes(initial);rows=[]
 for key,m in sorted(MISSIONS.items()):
  if m['campaign'] not in LEVEL_MISSION_CAMPAIGNS:continue
  status=saved.get(key);rating=first(status,2,1) if status is not None else None
  sim=sim_nodes.get(key);reason=scope_lock(m,scopes)
  if not reason:
   if rating is None:reason='Mission availability has not been returned by the server'
   elif rating in (1,2):reason='Mission is hidden or locked'
   elif not sim:reason='Complete this mission in the official game to unlock its simulation' if rating!=7 else 'Simulation requirements are not supported for this mission'
   elif sim['blocked']:reason=sim['blocked']
   elif balance(profile,15)<1:reason='No SIM tickets remain'
   elif energy(profile,sim['energyType'])<sim['cost']:reason='Not enough stored energy'
  rows.append(dict(id=key,name=__import__('inbox').localize(m['nameKey']),campaign=m['campaign'],mode=CAMPAIGN_LABELS[m['campaign']],map=m['map'],difficulty=m['difficulty'],progress=rating,stars=rating-4 if rating in (5,6,7) else 0,simReady=bool(sim and not reason),reason=reason,energyType=sim['energyType'] if sim else None,cost=sim['cost'] if sim else None))
 return rows

def simulate(session,payload,progress):
 """One selected official mission SIM batch, using existing energy and tickets."""
 if set(payload)-{'nodeId','maxSims'}:raise ValueError('Unknown mission simulation option')
 node_id=payload.get('nodeId');count=payload.get('maxSims',1)
 if not isinstance(node_id,str) or MISSIONS.get(node_id,{}).get('campaign') not in LEVEL_MISSION_CAMPAIGNS:raise ValueError('Choose a known story mission')
 if type(count)!=int or not 1<=count<=20:raise ValueError('Choose 1–20 simulations')
 import farming
 profile=account_snapshot(session)
 row=next(r for r in mission_browser(session._initial,profile) if r['id']==node_id)
 if not row['simReady']:raise ValueError(row['reason'])
 account=str(profile.get('allyCode') or '')
 if not account:raise ValueError('A confirmed account is required for mission simulation')
 profile,result=farming.run(session,dict(nodeId=node_id,maxSims=count,batchSize=count,crystalLimit=0),progress,expected_account=account)
 if str(profile.get('allyCode') or '')!=account:result['error']='Account changed during mission simulation; stopped for review'
 return profile,dict(result,accountId=account,checkedAt=time.time(),missions=mission_browser(session._initial,profile))

def options(session,profile):
 rows=[];scopes=locked_scopes(session._initial)
 for raw in session._initial.get(62,[]):
  job_control.checkpoint()
  status=decode(raw);identifier=first(status,1,b'');key=mission_key(decode(identifier));progress=first(status,2)
  if key not in ENTRY or not 3<=progress<7:continue
  m=MISSIONS.get(key)
  if not m or m['conditionalCost'] or len(m['cost'])!=1:continue
  c=m['cost'][0];kind=ENERGY_IDS.get(c.get('id'));cost=c.get('minQuantity',0)
  if c.get('type')!=8 or not kind or cost<=0 or cost!=c.get('maxQuantity'):continue
  if inbox.mod_drop_node(key,kind):
   room,reason=inbox.farm_capacity(session._initial,profile.get('serverTime',0),session)
   if not room:
    rows.append(dict(id=key,identifier=identifier,squad=None,energyType=kind,cost=cost,progress=progress,reason=reason))
    continue
  entry=dict(legacy_entry(session._initial,ENTRY[key]));entry['requirements']=list(entry['requirements'])
  if m['campaign'] in ('C01L','C01D'):entry['requirements'].append(dict(categoryId=['alignment_light' if m['campaign']=='C01L' else 'alignment_dark'],matchType=2))
  locked=scope_lock(m,scopes)
  if m['campaign']=='C01SP' and profile.get('level',60)<60:locked=locked or 'Fleet Battles opens at player level 60'
  limit=entry_limit(session._initial,m,profile['serverTime']);squad=None if locked else event_squad(session._initial,entry,7 if entry['supplied'] else 31 if m['campaign']=='C01MB' else 2 if m['campaign']=='C01L' else 3 if m['campaign']=='C01D' else 1)
  rows.append(dict(id=key,identifier=identifier,squad=squad,energyType=kind,cost=cost,progress=progress,reason=locked or (limit['reason'] if limit else 'No eligible squad' if squad is None else None)))
 return sorted(rows,key=lambda r:(r['progress']!=3,r['id']))

def stored_progress(session,identifier):
 """Read the server's current campaign rating for one exact mission id."""
 return max((first(decode(raw),2) for raw in session._initial.get(62,[]) if first(decode(raw),1)==identifier),default=0)

def priority_run(session,payload,progress):
 """Clear unfinished nodes first; resume the clear queue after each level-up.

 Native stars remain the source of truth. SIMs retain priority; starter
 accounts without tickets may replay a cleared ordinary mission using owned
 energy. This coordinates the existing client-result transport, not combat.
 """
 if set(payload)-{'crystalLimit','maxBattles','maxSims'}:raise ValueError('Unknown campaign priority option')
 budget=payload.get('crystalLimit',0);maximum=payload.get('maxBattles',1000);sim_limit=payload.get('maxSims',1000)
 if type(budget)!=int or not 0<=budget<=100000 or type(maximum)!=int or not 1<=maximum<=1000 or type(sim_limit)!=int or not 0<=sim_limit<=1000:raise ValueError('Set valid campaign limits')
 profile=account_snapshot(session);results=[];passes=[];totals=RewardTotals();spent=sims=battles=0;error=None;remaining=[];reason=None;declined=set()
 def absorb(label,callback):
  nonlocal profile,spent,sims,battles,error,remaining
  before=balance(profile,2);profile,result=callback()
  spent+=max(0,before-balance(profile,2),result.get('crystalsSpent',0));sims+=result.get('sims',0);battles+=result.get('battlesStarted',0)
  receipts=totals.receipts;totals.restore(result);totals.receipts+=receipts
  results.extend(result.get('results',[]));passes.append(dict(operation=label,level=profile.get('level'),sims=result.get('sims',0),battlesStarted=result.get('battlesStarted',0)))
  remaining=result.get('remaining',remaining);error=result.get('error')
  if any(r.get('status')=='unverified' for r in result.get('results',[])):error=error or 'Campaign progress could not be confirmed; stopped without retrying'
  if spent>budget:error='Campaign spending exceeded the remaining total crystal budget; stopped for review'
  progress(dict(current=label,results=list(results),passes=list(passes),crystalsSpent=spent,crystalLimit=budget,sims=sims,battlesStarted=battles,running=True,**totals.snapshot()))
  return result
 # A level can only rise 84 times. A no-level-progress guard also handles
 # exhausted energy/tickets without spinning or restarting the same batch.
 for _ in range(PLAYER_LEVEL_CAP+1):
  job_control.checkpoint()
  if battles>=maximum:reason='Campaign battle limit reached';break
  emit('Campaign priority · checking unfinished nodes first; existing three-star nodes excluded')
  cleared=absorb('Campaign three-star clears',lambda:run(session,dict(crystalLimit=max(0,budget-spent),maxBattles=maximum-battles),progress,excluded=declined))
  if error:break
  declined.update(r['activity'] for r in cleared.get('results',[]) if r.get('status')=='server-declined' and r.get('activity'))
  if battles>=maximum:reason='Campaign battle limit reached';break
  level=profile.get('level',PLAYER_LEVEL_CAP)
  replay_limit=min(20,maximum-battles) if level<STARTER_REPLAY_LEVEL else 0
  if level>=PLAYER_LEVEL_CAP or sims>=sim_limit and not replay_limit:break
  emit(f'Campaign priority · cleared-node XP toward level {level+1}, then recheck newly unlocked missions')
  leveling=dict(maxSims=max(0,sim_limit-sims),targetLevel=level+1,crystalLimit=max(0,budget-spent))
  if replay_limit:leveling['maxBattles']=replay_limit
  leveled=absorb('Low-level campaign mission loop',lambda:level_player(session,profile,leveling,progress,enrich_result=False))
  if error:break
  if profile.get('level',level)<=level:reason=leveled.get('reason') or 'No further player-level progress is available';break
 else:reason='Campaign progression pass limit reached'
 return finish_snapshot(session,profile),dict(results=results,passes=passes,remaining=remaining,crystalsSpent=spent,crystalLimit=budget,sims=sims,battlesStarted=battles,running=False,error=error,reason=reason,**totals.snapshot())

def run(session,payload,progress,excluded=None,included=None):
 if set(payload)-{'crystalLimit','maxBattles','nodeId','replayForXp'}:raise ValueError('Unknown campaign option')
 budget=payload.get('crystalLimit',0);maximum=payload.get('maxBattles',100)
 if type(budget)!=int or not 0<=budget<=100000 or type(maximum)!=int or not 1<=maximum<=1000:raise ValueError('Set a valid crystal budget and battle limit')
 replay=payload.get('replayForXp',False)
 if type(replay) is not bool:raise ValueError('Choose a valid starter XP replay option')
 if replay:
  if budget or maximum>20 or payload.get('nodeId') is not None or excluded is not None or included is not None:
   raise ValueError('Starter XP replays require a zero crystal budget, 1–20 battles and automatic eligible mission selection')
  profile=account_snapshot(session)
  return level_player(session,profile,dict(maxSims=0,maxBattles=maximum,targetLevel=min(STARTER_REPLAY_LEVEL,profile.get('level',STARTER_REPLAY_LEVEL)+1),crystalLimit=0),progress)
 node_id=payload.get('nodeId')
 if node_id is not None:
  if not isinstance(node_id,str) or node_id not in ENTRY or node_id not in MISSIONS:raise ValueError('Choose a known campaign mission')
  included={node_id} if included is None else set(included)&{node_id}
 import copy
 profile=account_snapshot(session);seen=set(excluded or ());results=[];spent=0;started=0;totals=RewardTotals();error=None;pending=[];refreshes=0
 account=str(profile.get('allyCode') or '')
 # An unknown Fleet entry/finish must survive another invocation on this
 # Session. Only a fresh saved three-star rating resolves it automatically.
 fleet_pending=getattr(session,'_fleet_clear_pending',{})
 session._fleet_clear_pending=fleet_pending
 for key,identifier in list(fleet_pending.items()):
  if key[0]!=account:continue
  if stored_progress(session,identifier)==7:del fleet_pending[key]
  else:
   reason='Previous Fleet battle could not be confirmed; stopped without retrying. Refresh and reconcile its result first.'
   return profile,dict(results=[dict(activity=key[1],status='unverified',reason=reason)],remaining=[],battlesStarted=0,crystalsSpent=0,crystalLimit=budget,running=False,error=reason,reconciliationNeeded=True,**totals.snapshot())
 def selected_options():return [r for r in options(session,profile) if included is None or r['id'] in included]
 def report(current):progress(dict(current=current,results=list(results),crystalsSpent=spent,crystalLimit=budget,battlesStarted=started,pendingVerification=len(pending),verificationRefreshes=refreshes,running=True,**totals.snapshot()))
 def reconcile():
  nonlocal profile,error,spent,refreshes
  if not pending:return
  before=balance(profile,2)
  expected_profile=profile
  try:
   local=getattr(session,'_smart_snapshot',None)
   fleet_row=next((r for r,_ in reversed(pending) if r['energyType']==3),None)
   profile=local.reconcile(fleet_frontier=fleet_row['identifier']) if local is not None and local.end_only and fleet_row else combat_checkpoints.fresh_campaign_stars(session,pending)
   refreshes+=1
  except Exception:
   error='Campaign batch could not be confirmed; stopped without retrying';return
  debit=max(0,before-balance(profile,2));spent+=debit
  if account and str(profile.get('allyCode') or '')!=account:
   error='Account identity changed during campaign verification; stopped without retrying'
  if debit:error='Campaign battles spent crystals unexpectedly; stopped without retrying'
  if fleet_row:
   expected=energy(expected_profile,3);actual=energy(profile,3)
   elapsed=max(0,profile.get('serverTime',0)-expected_profile.get('serverTime',0))
   rate=next((r.get('regenSeconds',0) for r in expected_profile.get('energy',[]) if r['type']==3),0)
   regeneration=int(elapsed/rate)+1 if rate and rate>0 else 1
   if actual<expected or (profile.get('level')==expected_profile.get('level') and actual>expected+regeneration):
    error='Fleet energy cost did not match the mission preview; stopped without retrying'
  for row,result in pending:
   after=stored_progress(session,row['identifier']);verified=after==7 and (not account or str(profile.get('allyCode') or '')==account)
   result.update(status='three stars' if verified else 'unverified',stars=3 if verified else None,serverProgressAfter=after)
   if row['energyType']==3 and verified:fleet_pending.pop((account,row['id']),None)
   if not verified:error=error or 'Three-star completion was not confirmed by the server; stopped without retrying'
  count=len(pending);pending.clear()
  emit(f'Campaign batch verified · {count} battle outcomes checked in one account refresh' if not error else error,'success' if not error else 'warning')
  report('Campaign batch stars verified' if not error else 'Campaign batch needs attention')
 initial_options=selected_options();battleable=[r for r in initial_options if not r['reason'] and r['id'] not in seen]
 if not initial_options:
  reason='No unlocked campaign mission currently needs a higher star rating'
  emit('Campaign scan · '+reason+'; no battles started','success')
  return profile,dict(results=[dict(activity='Campaign three-star clears',status='skipped',reason=reason)],remaining=[],battlesStarted=0,crystalsSpent=spent,crystalLimit=budget,running=False,error=None,**totals.snapshot())
 emit(f'Campaign scan · {len(initial_options)} incomplete nodes · {len(battleable)} battleable · checking stars after batches of up to 20 battles')
 for _ in range(maximum):
  job_control.checkpoint()
  row=next((r for r in selected_options() if not r['reason'] and r['id'] not in seen),None)
  if not row and pending:
   reconcile()
   if error:break
   row=next((r for r in selected_options() if not r['reason'] and r['id'] not in seen),None)
  if not row:break
  kind=row['energyType'];available=energy(profile,kind)
  if available<row['cost']:
   if pending:
    reconcile()
    if error:break
    available=energy(profile,kind)
   if available<row['cost']:
    quote=refill_quote(session._initial,kind,profile['serverTime'])
    if not quote or quote['price']>min(budget-spent,balance(profile,2)):
     seen.add(row['id']);results.append(dict(activity=row['id'],status='blocked',reason=energy_refills.reason(kind,'Energy exhausted or next refill exceeds remaining crystal limit')));continue
    before=balance(profile,2);account=profile.get('allyCode')
    try:
     profile,source=energy_refills.confirmed_purchase(session,profile,kind,quote);refreshes+=int(source!='response');debit=before-balance(profile,2);spent+=max(0,debit)
     if account and str(profile.get('allyCode'))!=str(account):error='Account identity changed after the campaign refill; stopped without retrying';break
     if debit!=quote['price'] or energy(profile,kind)<=available:error='Campaign refill cost or energy did not match the preview; stopped without retrying';break
    except Exception:error='Campaign refill could not be confirmed; stopped without retrying';break
  seen.add(row['id']);before_progress=stored_progress(session,row['identifier'])
  if before_progress>=7:
   results.append(dict(activity=row['id'],status='already three stars',stars=3,serverProgress=before_progress));continue
  emit(f"Campaign battle · {row['id']} · stored progress {before_progress}/7 · target 3 stars")
  try:
   start=field(1,row['identifier'])+field(7,1)
   if row['squad']:start+=field(4,row['squad'])
   if kind==3:
    if not account:
     error='A confirmed account is required for Fleet clears';break
    fleet_pending[(account,row['id'])]=row['identifier']
   started+=1
   _,response=enter_and_report_win(session,start,1,3,refresh=False);totals.receive(response)
   mission_meta=row.get('mission') or MISSIONS.get(row['id']) or {}
   composition=_capture_enemy_composition(session,row['id'],mission_meta.get('campaign','unknown'),row['squad'])
   # Only the known energy cost is reserved locally. Stars and newly unlocked
   # missions remain unconfirmed until the next batch read, never fabricated.
   profile=copy.deepcopy(profile)
   for e in profile.get('energy',[]):
    if e['type']==kind:e['current']=max(0,e['current']-row['cost'])
   result=dict(activity=row['id'],status='awaiting verification',stars=None,serverProgressBefore=before_progress,targetStars=3,energyType=kind,energy=row['cost'],mechanicsEvidence='client-reported campaign result')
   if composition:
    result['enemyCategories']=composition['categories']
    result['enemyUnits']=[unit['name'] for unit in composition['units']]
   results.append(result);pending.append((row,result));report(f"{row['id']} · submitted · {len(pending)} awaiting star check")
   # Fleet frontiers commonly expose only one node at a time. Re-read after
   # each clear so the next newly unlocked node enters this same run.
   if kind==3 or len(pending)>=20 or inbox.mod_drop_node(row['id'],kind) or getattr(session,'_smart_snapshot',None) is not None:
    reconcile()
    if error:break
  except RpcError as failure:
   results.append(dict(activity=row['id'],status='server-declined',reason=f'Server code {failure.code}'))
   if kind==3:
    if getattr(failure,'battle_started',None) is False:fleet_pending.pop((account,row['id']),None)
    else:
     error='Fleet battle finish could not be confirmed; stopped without retrying';break
   if failure.code in (4,5):error='The game session needs attention';break
   if pending:
    reconcile()
    if error:break
  except job_control.JobCancelled:raise
  except Exception:
   error='Campaign battle could not be confirmed; stopped without retrying';break
 if pending:reconcile()
 remaining=[dict(id=r['id'],reason='Server declined this node earlier in this run; paused without retrying' if r['id'] in (excluded or ()) else r['reason'] or 'Awaiting energy or another run') for r in selected_options()]
 return profile,dict(results=results,remaining=remaining,battlesStarted=started,verificationRefreshes=refreshes,crystalsSpent=spent,crystalLimit=budget,running=False,error=error,**totals.snapshot())

def level_mission_options(initial,profile,require_energy=True):
 """Find already three-starred story missions which can award player XP via SIM."""
 balances={entry['type']:entry['current'] for entry in profile.get('energy',[])};rows=[];scopes=locked_scopes(initial)
 for raw in initial.get(62,[]):
  status=decode(raw);identifier=first(status,1,b'');mission=MISSIONS.get(mission_key(decode(identifier)))
  if first(status,2)!=7 or not mission or mission['campaign'] not in LEVEL_MISSION_CAMPAIGNS:continue
  if scope_lock(mission,scopes):continue
  if not mission['grind'] or mission['conditionalCost'] or mission['cap'] or mission['cooldown'] or len(mission['cost'])!=1:continue
  cost=mission['cost'][0];kind=ENERGY_IDS.get(cost.get('id'));amount=cost.get('minQuantity',0)
  if cost.get('type')!=8 or kind not in (1,3,5,6) or amount<=0 or amount!=cost.get('maxQuantity') or require_energy and balances.get(kind,0)<amount:continue
  if inbox.mod_drop_node(mission_key(decode(identifier)),kind) and not inbox.farm_capacity(initial,profile.get('serverTime',0))[0]:continue
  rows.append(dict(id=mission_key(decode(identifier)),identifier=identifier,mission=mission,energyType=kind,cost=amount))
 priority={1:0,5:1,3:2,6:3}
 return sorted(rows,key=lambda row:(-row['mission']['difficulty'],priority[row['energyType']],row['id']))


def _replay_path(session):
 if native_session(session) and getattr(session,'endpoint',None):
  from runtime_config import data_directory
  player=text(session._initial,1)
  if not player:raise ValueError('A confirmed native account is required for starter XP replays')
  return data_directory()/'campaign-xp-replays'/(hashlib.sha256(player.encode()).hexdigest()+'.json')
 return None

def _replay_history(session):
 """One credential-free pending write survives Session and process reloads."""
 path=_replay_path(session)
 def unique(pairs):
  value=dict(pairs)
  if len(value)!=len(pairs):raise ValueError('Duplicate starter replay history field')
  return value
 if path is None:value=copy.deepcopy(getattr(session,'_campaign_xp_history',dict(schema=1,pending=None,paused=None)))
 else:
  try:
   if path.stat().st_size>32768:raise ValueError('Starter replay history is too large')
   value=json.loads(path.read_text(encoding='utf8'),object_pairs_hook=unique)
  except FileNotFoundError:value=dict(schema=1,pending=None,paused=None)
 valid_hash=lambda v:type(v) is str and len(v)==64 and all(c in '0123456789abcdef' for c in v)
 if (not isinstance(value,dict) or set(value)!={'schema','pending','paused'} or type(value['schema']) is not int or value['schema']!=1
     or value['paused'] is not None and not valid_hash(value['paused'])):raise ValueError('Starter replay history needs reconciliation; no battle sent')
 pending=value['pending']
 if pending is not None:
  if (not isinstance(pending,dict) or set(pending)!={'id','state','fingerprint','requestHash','mission'}
      or type(pending['id']) is not str or len(pending['id'])!=32 or any(c not in '0123456789abcdef' for c in pending['id'])
      or pending['state'] not in ('starting','finishing','acknowledged','uncertain')
      or not valid_hash(pending['fingerprint']) or not valid_hash(pending['requestHash'])
      or type(pending['mission']) is not str or not 1<=len(pending['mission'])<=200):
   raise ValueError('Starter replay history needs reconciliation; no battle sent')
 return path,value

def _save_replay_history(session,path,value):
 if path is None:session._campaign_xp_history=copy.deepcopy(value);return
 path.parent.mkdir(parents=True,exist_ok=True);temporary=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
 try:
  with temporary.open('x',encoding='utf8') as stream:
   json.dump(value,stream,separators=(',',':'));stream.flush();os.fsync(stream.fileno())
  os.replace(temporary,path)
 finally:temporary.unlink(missing_ok=True)

def _replay_mark(session,token,state,paused=None):
 with _REPLAY_LOCK:
  path,value=_replay_history(session)
  if not value['pending'] or value['pending']['id']!=token:raise ValueError('Starter XP replay history changed; reconcile before more battles')
  if state in ('verified','no-progress','rejected'):
   value.update(pending=None,paused=paused)
  else:value['pending']['state']=state
  _save_replay_history(session,path,value)

def _replay_fingerprint(profile,row):
 return hashlib.sha256(json.dumps([str(profile.get('allyCode') or ''),profile.get('level'),profile.get('xp'),row['id'],hashlib.sha256(row['squad']).hexdigest()],separators=(',',':')).encode()).hexdigest()

def _replay_begin(session,profile,row,request):
 with _REPLAY_LOCK:
  path,value=_replay_history(session);fingerprint=_replay_fingerprint(profile,row)
  if value['pending']:raise ValueError('An earlier starter XP battle is unconfirmed; no repeat sent')
  if value['paused']==fingerprint:raise ValueError('This unchanged starter XP route did not advance; no repeat sent')
  token=uuid.uuid4().hex
  value['pending']=dict(id=token,state='starting',fingerprint=fingerprint,requestHash=hashlib.sha256(request).hexdigest(),mission=row['id'])
  _save_replay_history(session,path,value);return token

def _owned_replay_squad(initial,squad):
 """Reject supplied/support/inherited cells even on a cleared ordinary node."""
 try:
  inventory=initial.get(5,[])
  if len(inventory)!=1:return False
  owned={}
  for raw in decode(inventory[0]).get(1,[]):
   unit=decode(raw);identifier=text(unit,1)
   if not identifier or identifier in owned:return False
   owned[identifier]=text(unit,2)
  party=decode(squad);cells=[decode(raw) for raw in party.get(1,[])];seen=set();slots=set()
  if first(party,4)!=2 or not 1<=len(cells)<=5:return False
  for cell in cells:
   identifier=text(cell,1);slot=first(cell,3);role=first(cell,12,1)
   if (identifier in seen or identifier not in owned or text(cell,2)!=owned[identifier]
       or type(slot) is not int or not 0<=slot<=4 or slot in slots or role!=(2 if slot==0 else 1)
       or text(cell,18) or first(cell,19)):return False
   seen.add(identifier);slots.add(slot)
  return 0 in slots
 except (ValueError,TypeError,KeyError):return False

def starter_replay_options(session,profile):
 """Only already-cleared normal Light Side story nodes, with owned energy."""
 if not 1<=profile.get('level',STARTER_REPLAY_LEVEL)<STARTER_REPLAY_LEVEL or balance(profile,15)>0:return []
 rows=[]
 for row in level_mission_options(session._initial,profile):
  mission=row['mission'];entry=ENTRY.get(row['id'],{})
  if (mission['campaign']!='C01L' or mission['difficulty']!=4 or row['energyType']!=1
      or entry.get('supplied') or entry.get('forcedSquad') or entry.get('combat')!=1):continue
  entry=legacy_entry(session._initial,entry)
  rules=list(entry['requirements'])+[dict(categoryId=['alignment_light'],matchType=2)]
  squad=event_squad(session._initial,dict(requirements=rules,combat=1),2)
  if squad and _owned_replay_squad(session._initial,squad):rows.append(dict(row,squad=squad))
 return sorted(rows,key=lambda row:(row['cost'],row['id']))

def starter_replay(session,profile,maximum,target,progress):
 """Existing client-reported battle transport; every XP gain needs a fresh read.

 A three-star rating never authorizes a second report. Actual saved XP,
 account identity and the complete energy debit are checked after each battle.
 No energy purchases are available on this bounded starter path.
 """
 results=[];started=0;spent=0;refreshes=0;error=None;reason=None;totals=RewardTotals()
 try:
  _,history=_replay_history(session)
  if history['pending']:raise ValueError('An earlier starter XP battle is unconfirmed; no repeat sent')
 except (OSError,ValueError,TypeError) as failure:
  return profile,dict(results=[dict(activity='Starter XP replay',status='unverified',reason=str(failure))],battlesStarted=0,sims=0,crystalsSpent=0,error=str(failure),reconciliationNeeded=True,verificationRefreshes=0)
 for _ in range(maximum):
  job_control.checkpoint()
  if profile.get('level',target)>=min(target,STARTER_REPLAY_LEVEL):break
  if balance(profile,15)>0:reason='SIM tickets are now available; returning to the SIM planner';break
  options_now=starter_replay_options(session,profile)
  if not options_now:reason='No owned-energy cleared starter mission and eligible owned squad are available; no refill purchased';break
  row=options_now[0];before=copy.deepcopy(profile);request=field(1,row['identifier'])+field(4,row['squad'])+field(7,1);token=None;phase='admission'
  try:
   token=_replay_begin(session,profile,row,request)
   emit(f"Starter XP replay · {row['id']} · {row['cost']} owned energy · no SIM tickets or crystals")
   phase='entry';started+=1;response=session.rpc('BattleRpc','BattleStart',request);packet=first(response,1,b'')
   if not packet:raise ValueError('Battle entry returned no native packet')
   _replay_mark(session,token,'finishing');phase='finish'
   response=session.rpc('BattleRpc','BattleFinish',win_payload(packet,1,3));totals.receive(response)
   _replay_mark(session,token,'acknowledged');phase='checkpoint'
   bonus=level_energy_bonus({2:response.get(1,[])},row['energyType'])
   profile=combat_checkpoints.fresh_campaign_stars(session,[(row,{})]);refreshes+=1
   debit=max(0,balance(before,2)-balance(profile,2));spent+=debit
   elapsed=max(0,profile.get('serverTime',0)-before.get('serverTime',0));rate=next((e.get('regenSeconds',0) for e in before.get('energy',[]) if e['type']==1),0)
   regeneration=int(elapsed/rate)+1 if rate and rate>0 else 1
   expected=energy(before,1)+bonus-row['cost'];actual=energy(profile,1)
   identity=bool(before.get('allyCode')) and str(profile.get('allyCode') or '')==str(before['allyCode'])
   native_player=decode(first(session._initial,2,b''))
   if native_session(session) and (str(first(native_player,19))!=str(profile.get('allyCode')) or first(native_player,3)!=profile.get('level') or first(native_player,2)!=profile.get('xp')):
    raise ValueError('Saved native player values do not match the XP checkpoint')
   if not identity or debit or stored_progress(session,row['identifier'])!=7 or not expected<=actual<=expected+regeneration:
    raise ValueError('Starter replay identity, energy, crystals or saved mission did not match')
   advanced=(type(profile.get('level')) is int and type(profile.get('xp')) is int
             and profile['level']>=before['level'] and profile['xp']>before['xp'])
   if not advanced:
    _replay_mark(session,token,'no-progress',_replay_fingerprint(profile,row));token=None
    error='The saved player XP did not advance after the starter battle; unchanged replays paused'
    results.append(dict(activity=row['id'],status='no progress',reason=error,mechanicsEvidence='client-reported campaign result'));break
   _replay_mark(session,token,'verified');token=None
   results.append(dict(activity=row['id'],status='level progress',battleCount=1,energy=row['cost'],energyType=1,energyBonus=bonus,levelFrom=before['level'],levelTo=profile['level'],xpFrom=before['xp'],xpTo=profile['xp'],confirmation='fresh saved account state',mechanicsEvidence='client-reported campaign result'))
   emit(f"Starter XP verified · level {before['level']} → {profile['level']} · XP {before['xp']} → {profile['xp']}",'success')
   progress(dict(current='Starter XP replay',results=list(results),battlesStarted=started,sims=0,crystalsSpent=spent,running=True,**totals.snapshot()))
  except job_control.JobCancelled:raise
  except Exception as failure:
   refused=isinstance(failure,RpcError) and phase=='entry'
   if token:
    if refused:
     # A definite refusal accepted no entry. Stop this invocation, but a
     # later relink/resource refresh may legitimately reuse the same party.
     _replay_mark(session,token,'rejected')
    else:_replay_mark(session,token,'uncertain')
   error=(f'Starter XP battle entry was declined (server code {failure.code}); stopped without retrying' if refused else
          str(failure) if phase=='admission' else f'Starter XP battle could not be confirmed during {phase}; stopped without retrying')
   results.append(dict(activity=row['id'],status='server-declined' if refused else 'blocked' if phase=='admission' else 'unverified',reason=error,phase=phase,responseCode=getattr(failure,'code',None),mechanicsEvidence='client-reported campaign result'));break
 if not error and profile.get('level',target)<min(target,STARTER_REPLAY_LEVEL):reason=reason or 'Starter replay battle limit reached before the next level'
 return profile,dict(results=results,battlesStarted=started,sims=0,crystalsSpent=spent,error=error,reason=reason,reconciliationNeeded=bool(error and any(r.get('status')=='unverified' for r in results)),verificationRefreshes=refreshes,**totals.snapshot())

def level_player(session,profile,payload,progress,enrich_result=True):
 """Advance player XP with native SIMs and verified, explicitly budgeted refills."""
 if set(payload)-{'maxSims','maxBattles','targetLevel','batchSize','crystalLimit'}:raise ValueError('Unknown player-level mission option')
 maximum=payload.get('maxSims',1000);replay_limit=payload.get('maxBattles',0);target=payload.get('targetLevel',PLAYER_LEVEL_CAP);batch=payload.get('batchSize',20);budget=payload.get('crystalLimit',0)
 if (type(maximum)!=int or not 0<=maximum<=1000 or type(replay_limit)!=int or not 0<=replay_limit<=20 or not maximum and not replay_limit
     or type(target)!=int or not 1<=target<=PLAYER_LEVEL_CAP or type(batch)!=int or not 1<=batch<=20 or type(budget)!=int or not 0<=budget<=100000):raise ValueError('Set a valid mission SIM limit, starter battle limit, player-level target, batch size and crystal limit')
 start_level=profile.get('level');start_xp=profile.get('xp',0);results=[];sims=0;replay_battles=0;crystals=0;refills=0;totals=RewardTotals();error=None;reason=None;pending=0;expected_items={};pending_kinds=set();refreshes=0;reconciliation_needed=False
 def reconcile():
  nonlocal profile,pending,expected_items,error,crystals,refreshes
  expected=profile;profile=account_snapshot(session);refreshes+=1
  crystals+=max(0,balance(expected,2)-balance(profile,2))
  if profile.get('level')!=expected.get('level') or profile.get('xp')!=expected.get('xp') or not all(receipt_state.verify_resources(expected,profile,expected_items,session._initial,k) for k in pending_kinds):
   error='Player-level mission state did not match the batch receipts; stopped without retrying'
  pending=0;expected_items={};pending_kinds.clear()
 if type(start_level)!=int or type(start_xp)!=int or start_level>=target:
  return profile,dict(results=[dict(activity='Player-level mission loop',status='skipped',reason='Player level target is already met or unavailable')],sims=0,battlesStarted=0,level=start_level,xp=start_xp,crystalsSpent=0,crystalLimit=budget,refills=0,targetLevel=target,running=False,error=None,**totals.snapshot())
 while profile.get('level',start_level)<target and (sims<maximum or replay_battles<replay_limit):
  job_control.checkpoint();options_now=level_mission_options(session._initial,profile)
  # GRINDTICKET is native currency 15. A low-level account can run out long
  # before energy; never request a larger batch or buy unusable energy.
  tickets=balance(profile,15)
  if tickets<=0:
   if pending:
    reconcile()
    if error:break
   if replay_battles<replay_limit and profile.get('level',STARTER_REPLAY_LEVEL)<STARTER_REPLAY_LEVEL:
    profile,replay_result=starter_replay(session,profile,replay_limit-replay_battles,target,progress)
    replay_battles+=replay_result['battlesStarted'];crystals+=replay_result['crystalsSpent'];refreshes+=replay_result['verificationRefreshes']
    receipts=totals.receipts;totals.restore(replay_result);totals.receipts+=receipts;results.extend(replay_result['results'])
    error=replay_result.get('error');reason=replay_result.get('reason');reconciliation_needed=replay_result.get('reconciliationNeeded',False)
    if not error and balance(profile,15)>0 and sims<maximum:continue
    if not error and profile.get('level',start_level)<target and not reason:reason='Starter XP replays stop at level 6; further progress uses the ordinary campaign planner'
    break
   reason='No SIM tickets remain; no energy refill purchased';break
  if sims>=maximum:reason='Mission SIM limit reached before the player-level target';break
  if not options_now:
   if pending:
    reconcile()
    if error:break
    continue
   eligible=level_mission_options(session._initial,profile,require_energy=False)
   if not eligible:reason='No already three-starred eligible mission is available for player XP';break
   refill_options=[]
   for candidate in eligible:
    quote=refill_quote(session._initial,candidate['energyType'],profile['serverTime'])
    if quote and quote['price']<=min(budget-crystals,balance(profile,2)):
     refill_options.append((quote['price'],candidate['energyType'],candidate['id'],candidate,quote))
   if not refill_options:reason='; '.join(dict.fromkeys(energy_refills.reason(r['energyType'],'Energy exhausted; next verified refill exceeds the remaining crystal limit or balance, or is unavailable') for r in eligible));break
   _,kind,_,row,quote=min(refill_options,key=lambda choice:choice[:3]);available=energy(profile,kind);before_crystals=balance(profile,2);old_code=str(profile.get('allyCode') or '')
   try:
    refreshed,source=energy_refills.confirmed_purchase(session,profile,kind,quote);refreshes+=int(source!='response')
   except Exception:
    error='Player-level energy refill could not be confirmed; stopped without retrying';break
   debit=before_crystals-balance(refreshed,2);crystals+=max(0,debit);profile=refreshed
   if old_code and str(profile.get('allyCode') or '')!=old_code:
    error='Account identity changed after the player-level refill; stopped without retrying';break
   if debit!=quote['price'] or energy(profile,kind)<=available or energy(profile,kind)<row['cost']:
    error='Player-level refill cost or energy did not match the quote; stopped without retrying';break
   refills+=1;results.append(dict(activity='Player-level energy refill',status='purchased',energyType=kind,energyGained=energy(profile,kind)-available,crystals=debit,confirmationSource=source))
   emit(f"Player-level energy refill verified · energy type {kind} · +{energy(profile,kind)-available} energy · {debit} crystals · {crystals}/{budget} used",'success')
   progress(dict(current='Player-level energy refill',results=list(results),sims=sims,crystalsSpent=crystals,crystalLimit=budget,refills=refills,running=True,**totals.snapshot()))
   continue
  row=options_now[0];available=energy(profile,row['energyType']);count=min(batch,available//row['cost'],maximum-sims,tickets)
  mod_drop=inbox.mod_drop_node(row['id'],row['energyType'])
  if mod_drop:
   room,reason=inbox.farm_capacity(session._initial,profile.get('serverTime',0),session)
   if not room:break
   count=min(count,room)
  if count<=0:break
  before_level=profile.get('level',0);before_xp=profile.get('xp',0);before_energy=available;before_crystals=balance(profile,2)
  request=field(1,field(1,row['identifier'])+field(2,count))+field(2,1)
  try:
   response=session.rpc('BattleRpc','RedeemGrindTicketsMulti',request)
   totals.receive({1:response.get(2,[])})
   projected=None if mod_drop or getattr(getattr(session,'_smart_snapshot',None),'end_only',False) else receipt_state.sim_level_resources(profile,response,row['energyType'],row['cost'],count)
   if projected:
    if not pending:
     from shop import inventory_counts
     expected_items=inventory_counts(session._initial)
    refreshed,drops=projected
    for key,quantity in drops.items():expected_items[key]=expected_items.get(key,0)+quantity
    pending+=1;pending_kinds.add(row['energyType'])
   else:
    refreshed=account_snapshot(session);refreshes+=1
    # Level changes require native unlock/quest state. The current receipt's
    # energy bonus and XP checks below still apply to the complete batch.
    pending=0;expected_items={};pending_kinds.clear()
  except RpcError as failure:
   error=f'Player-level mission SIM was rejected by the server (code {failure.code}); stopped without retrying'
   results.append(dict(activity=row['id'],status='server-declined',reason=error));break
  except Exception:
   error='Player-level mission SIM could not be confirmed; stopped without retrying'
   results.append(dict(activity=row['id'],status='unverified',reason=error));break
  old_code=str(profile.get('allyCode') or '');new_code=str(refreshed.get('allyCode') or '')
  if old_code and new_code!=old_code:
   error='Account identity changed after the mission SIM; stopped without retrying'
   results.append(dict(activity=row['id'],status='unverified',reason=error));break
  after_level=refreshed.get('level',before_level);after_xp=refreshed.get('xp',before_xp)
  unexpected_debit=max(0,before_crystals-balance(refreshed,2));crystals+=unexpected_debit
  if unexpected_debit:
   error='Player-level mission spent crystals unexpectedly; stopped without retrying';profile=refreshed;break
  try:bonus=level_energy_bonus(response,row['energyType'])
  except (ValueError,TypeError):
   error='Mission energy bonus could not be confirmed; stopped without retrying';profile=refreshed;break
  expected_energy=count*row['cost'];used_energy=before_energy+bonus-energy(refreshed,row['energyType'])
  advanced=after_level>before_level or (after_level==before_level and after_xp>before_xp)
  if used_energy<expected_energy-1 or used_energy>expected_energy:
   error='Mission energy use did not match the SIM count; stopped without retrying'
   results.append(dict(activity=row['id'],status='unverified',reason=error,expectedEnergy=expected_energy,observedEnergy=used_energy));profile=refreshed;break
  if not advanced:
   error='The server accepted the SIMs but player XP did not advance; stopped without retrying'
   results.append(dict(activity=row['id'],status='unverified',reason=error,simCount=count,energy=expected_energy));profile=refreshed;break
  profile=refreshed;sims+=count
  row_result=dict(activity=row['id'],status='level progress',simCount=count,energy=expected_energy,energyBonus=bonus,energyType=row['energyType'],levelFrom=before_level,levelTo=after_level,xpFrom=before_xp,xpTo=after_xp)
  results.append(row_result);emit(f"⚔️ Mission leveling · Lv {before_level} → {after_level} · {count} SIMs · ⚡ {expected_energy} energy",'success')
  progress(dict(current='Player-level mission loop',level=after_level,xp=after_xp,sims=sims,results=list(results),crystalsSpent=crystals,crystalLimit=budget,refills=refills,running=True,**totals.snapshot()))
  if pending>=10:
   reconcile()
   if error:break
 if pending:
  try:reconcile()
  except Exception:error=error or 'The final player-level batch could not be confirmed; stopped without retrying'
 if not error and profile.get('level',start_level)<target:
  reason=reason or ('Mission SIM limit reached before the player-level target' if sims>=maximum else 'No currently cleared eligible mission or no energy left; resumes from the next available mission on a later run')
  results.append(dict(activity='Player-level mission loop',status='paused',reason=reason,level=profile.get('level',start_level),xp=profile.get('xp',start_xp)))
  emit('Player-level mission loop paused · '+reason)
 elif not error:
  results.append(dict(activity='Player-level mission loop',status='complete',reason='Player level target reached',level=profile.get('level',target),xp=profile.get('xp',start_xp)))
 return (finish_snapshot(session,profile) if enrich_result else profile),dict(results=results,sims=sims,battlesStarted=replay_battles,level=profile.get('level'),xp=profile.get('xp'),crystalsSpent=crystals,crystalLimit=budget,refills=refills,verificationRefreshes=refreshes,targetLevel=target,running=False,error=error,reason=reason,reconciliationNeeded=reconciliation_needed,**totals.snapshot())
