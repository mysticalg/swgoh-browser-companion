"""Sequential account routines with one shared crystal allowance and visible blocked steps."""
import gzip,json
from pathlib import Path
from protocol import decode,first,text,account_snapshot
import smart_snapshot
import activities,events,free_rewards,conquest,farming,shop,guild,challenge_quests
import legends
import upgrades,campaigns,arena,objectives,questcombat
import fleet,coliseum,era_arena
import objective_resources,scavenger
import modquests,questmodlevels,questshipments,queststores,questdonations,questcollection,questskills,questgear,modfarm,modmanage,datacrons,lightspeed,questpacks,questera,questtraining,questpromotions
import territory,grand_arena
import operation_progress as op
import operation_log,energy_refills
import smart_preflight,smart_burst_intents
from rewards import RewardTotals
with gzip.open(Path(__file__).with_name('relic-targets.json.gz'),'rt',encoding='utf8') as f:RELICS=json.load(f)
STEPS=['free','quests','dailies','arena','campaigns','events','conquest','relics','farming','shop','raids','ships','coliseum','eraArena','tb','gac','mods','datacrons','manageMods']
ORDER_VERSION=1
NATIVE_BURST_VERSION=1
SNAPSHOT_POLICY='start-end-v1'

def planned_stages(steps,auto,resources,goal,farm_node):
 """Upper bound: unnecessary shipment/farming steps can be skipped."""
 n=sum(s in steps for s in ('free','quests','dailies','coliseum','events','eraArena','arena','conquest','campaigns','shop','raids','tb','gac','mods','datacrons','manageMods'))
 n+=int('quests' in steps and 'arena' not in steps)
 n+=int('ships' in steps and not(resources and goal))
 if auto:n+=1+int('events' in steps)
 if auto and (goal or 'quests' in steps):n+=1+2*resources
 if auto and 'quests' in steps:n+=16+2*int(resources and not goal)
 if goal and not resources:n+=4
 if resources and (goal or 'quests' in steps):n+=3
 if resources and 'quests' in steps:n+=3
 n+=int('farming' in steps and bool(farm_node))+int('dailies' in steps)+int('free' in steps or 'quests' in steps)+3*int('quests' in steps)
 n+=int('campaigns' in steps and ('free' in steps or 'quests' in steps))
 n+=int('campaigns' in steps and ('quests' in steps or auto))
 n+=3*int('dailies' in steps)
 n+=1+2*int('dailies' in steps) # Energy quota, ready daily claims and changed-state claim recheck.
 return max(1,n)

def relic_plan(initial,profile):
 materials={text(decode(r),1):first(decode(r),2) for r in decode(first(initial,5,b'')).get(5,[])};nodes=farming.nodes(initial,profile);offers=shop.offers(initial,profile);rows=[]
 for target in RELICS:
  matches=[n for n in nodes if target['name'] in farming.DROPS.get(n['id'],[]) and not n['blocked']]
  rows.append(dict(**target,owned=materials.get(target['id'],0),nodes=[dict(id=n['id'],cost=n['cost'],energyType=n['energyType'],name=n['name']) for n in sorted(matches,key=lambda n:(n['cost'],n['id']))],shopOffers=sum(o.get('iconId')==target['id'] for o in offers),source='Cleared farming node' if matches else 'No direct cleared farming node; check earned event/raid rewards, shop or scavenger conversion'))
 return rows

@energy_refills.configured
@smart_snapshot.tracked(end_only=True)
def run(session,payload,progress):
 if set(payload)-({'steps','crystalLimit','shopLimits','farmNode','relicStock','conquestShare','legendGoal','autoUpgrades','upgradeCreditLimit','shipCreditLimit','autoResources','autoFarming','prioritizeQuests','repeatQuestCombat','nativeSimBurstLimit'}|energy_refills.KEYS):raise ValueError('Unknown Smart complete setting')
 native_burst_limit=payload.get('nativeSimBurstLimit',1)
 if type(native_burst_limit)!=int or not 1<=native_burst_limit<=3:raise ValueError('Choose a native SIM burst limit from 1 to 3')
 if getattr(getattr(session,'_smart_snapshot',None),'end_only',False):native_burst_limit=1
 goal=payload.get('legendGoal','')
 if goal and goal not in {g['id'] for g in legends.GOALS}:raise ValueError('Choose a supported Galactic Legend')
 resources=payload.get('autoResources',True)
 if type(resources)!=bool:raise ValueError('Invalid automatic resource setting')
 auto_farming=payload.get('autoFarming',False)
 if type(auto_farming)!=bool:raise ValueError('Invalid automatic farming setting')
 prioritize_quests=payload.get('prioritizeQuests',False)
 if type(prioritize_quests)!=bool:raise ValueError('Invalid quest priority setting')
 repeat_combat=payload.get('repeatQuestCombat',True)
 if type(repeat_combat)!=bool:raise ValueError('Invalid quest repeat setting')
 auto=payload.get('autoUpgrades',False);upgrade_limit=payload.get('upgradeCreditLimit',0)
 if type(auto)!=bool or type(upgrade_limit)!=int or not 0<=upgrade_limit<=10**12:raise ValueError('Select a Legend goal and valid upgrade credit limit')
 steps=payload.get('steps',STEPS);budget=payload.get('crystalLimit',0);stock=payload.get('relicStock',100);share=payload.get('conquestShare',50)
 if not isinstance(steps,list) or any(s not in STEPS for s in steps) or len(set(steps))!=len(steps):raise ValueError('Choose supported Smart complete activities')
 if energy_refills.enabled() and 'quests' in steps:prioritize_quests=True
 if type(budget)!=int or not 0<=budget<=100000 or type(stock)!=int or not 0<=stock<=10000 or type(share)!=int or not 0<=share<=100:raise ValueError('Invalid crystal limit, Conquest share or relic stock target')
 limits=payload.get('shopLimits',{})
 if not isinstance(limits,dict) or any(not str(k).isdigit() or int(k) in (3,13) or int(k) not in shop.CURRENCIES.values() or type(v)!=int or not 0<=v<=10**12 for k,v in limits.items()):raise ValueError('Invalid shop currency limits')
 ship_limit=payload.get('shipCreditLimit',0)
 if type(ship_limit)!=int or not 0<=ship_limit<=10**12:raise ValueError('Invalid ship building material limit')
 profile=account_snapshot(session)
 smart_burst_intents.guard_profile(profile) # Unknown prior bursts block every Smart mutation, including refill preflight.
 if resources:
  if 'shipCreditLimit' not in payload:ship_limit=farming.balance(profile,19)
  limits={**objective_resources.limits(profile,budget),**limits}
 if auto and resources and 'upgradeCreditLimit' not in payload:upgrade_limit=farming.balance(profile,1)
 spent=0;results=[];details={};totals=RewardTotals();error=None
 if profile.get('level',85)<85 and any(step in steps for step in ('quests','campaigns')):
  if budget==0:operation_log.emit('Player-level energy refills disabled · this run has a crystal limit of 0')
  if not auto:
   results.append(dict(activity='Owned-material character upgrades',status='skipped',reason='Apply upgrades is disabled; credits and training materials will not be used for character upgrades'))
   operation_log.emit('Character upgrades skipped · enable Apply upgrades to use owned credits and training materials')
 def emit(current=None):progress(dict(results=list(results),details=dict(details),current=current,crystalsSpent=spent,crystalLimit=budget,running=True,**totals.snapshot()))
 def allowance():return min(max(0,budget-spent),farming.balance(profile,2))
 def upgrade_allowance():
  used=sum(r.get('creditsSpent',0) for r in details.values() if isinstance(r,dict))
  return max(0,min(farming.balance(profile,1),upgrade_limit-used))
 def ship_allowance():
  if 'shipCreditLimit' not in payload:return farming.balance(profile,19)
  used=0
  for result in details.values():
   if not isinstance(result,dict):continue
   used+=max(result.get('shipCreditsSpent',0),result.get('shipMaterialsSpent',0))
   costs=result.get('spent',{})
   if isinstance(costs,dict):used+=costs.get(19,costs.get('19',0))
  return max(0,min(farming.balance(profile,19),ship_limit-used))
 def campaign_state():
  return (profile.get('level'),tuple(sorted((u.get('definition',''),u.get('level',0),u.get('stars',0),u.get('gear',0),u.get('relic',0)) for u in profile.get('roster',[]))))
 stage_index=0;stage_total=planned_stages(steps,auto,resources,goal,payload.get('farmNode'))
 def stage(label,callback,*,controls=True):
  nonlocal stage_index
  with op.stage(label,stage_index,max(stage_total,stage_index+1)):_stage(label,callback,controls=controls)
  stage_index+=1
 def _stage(label,callback,*,controls=True):
  nonlocal profile,spent,error
  import live_controls
  if controls:profile=live_controls.boundary(session,profile)
  manual_before=getattr(session,'_manual_crystals_spent',0)
  before=farming.balance(profile,2);emit(label)
  try:
   value=callback();profile,result=value[:2];details[label]=result
   if len(value)>2:details[label+' reward claims']=value[2]
   reported=result.get('crystalsSpent',result.get('spent',0))
   if isinstance(reported,dict):reported=reported.get(2,reported.get('2',0))
   manual_spent=getattr(session,'_manual_crystals_spent',0)-manual_before
   debit=max(0,before-farming.balance(profile,2)-manual_spent);spent+=max(debit,reported if isinstance(reported,int) else 0)
   previous_receipts=totals.receipts;totals.restore(result);totals.receipts+=previous_receipts
   uncertain=any(r.get('status')=='unverified' for r in result.get('results',[]))
   problem=result.get('error');results.append(dict(activity=label,status='needs attention' if problem or uncertain else 'finished',reason=problem))
   local_snapshot=getattr(session,'_smart_snapshot',None)
   if local_snapshot is not None and local_snapshot.end_only and not local_snapshot.valid:raise smart_snapshot.LocalStateUnavailable(local_snapshot.stop_reason or 'Local state could not be confirmed; ending for the final account update')
   if problem and label=='Free rewards and inbox' and problem.startswith('A request could not be confirmed.') and not uncertain:
    # A claim with no response must never be replayed. Reconcile the account
    # once; if identity and crystal balance are intact, independent selected
    # work such as campaign missions may continue from the fresh snapshot.
    try:
     refreshed=session.account();same_account=bool(refreshed.get('allyCode')) and str(refreshed.get('allyCode'))==str(profile.get('allyCode') or '')
     crystal_debit=max(0,before-farming.balance(refreshed,2));spent+=crystal_debit
     if not same_account:raise RuntimeError('The account changed during claim reconciliation')
     if crystal_debit:raise RuntimeError('Crystals changed during the unconfirmed free claim; stopped for review')
     profile=refreshed;result['reconciledAfterUnknownClaim']=True
     operation_log.emit('Free reward response was unconfirmed; account refreshed once, claim not retried, continuing selected activities','warning')
    except Exception:
     error='The free reward claim could not be confirmed and its account state could not be safely reconciled; stopped before continuing'
   elif uncertain or problem and any(t in problem.lower() for t in ('could not be confirmed','did not match','session','without retrying')):error=problem or 'An action could not be verified; stopped before more spending'
   if spent>budget:error='Observed crystal spending exceeded the allowance; stopped for review'
  except Exception as failure:
   detail=str(failure).strip()
   cause=type(failure).__name__+(f': {detail[:240]}' if detail else '')
   error=f'{label} could not be confirmed: {cause}; stopped before continuing'
   from rpc_diagnostics import failure_context
   details[label]=dict(results=[],error=cause,errorType=type(failure).__name__,**failure_context(failure))
   operation_log.emit(f'{label}: {cause}','warning')
   results.append(dict(activity=label,status='unverified',reason=error))
  emit(label)
 gw_checked=None
 def prepare_galactic_war(label):
  import galactic_war_unlock
  if galactic_war_unlock.availability(session,profile)['state']=='available':return
  used=sum(details.get(name,{}).get('sims',0) for name in ('Campaign three-star clears','Campaign clears after quest and roster progress','Galactic War unlock prerequisites','Galactic War unlock after quest progress'))
  sim_limit=1000 if repeat_combat or 'campaigns' in steps else 1
  stage(label,lambda:galactic_war_unlock.prepare(session,profile,allow_progress=any(s in steps for s in ('quests','campaigns')),crystal_limit=allowance(),max_sims=max(0,sim_limit-used),progress=op.observe))
 def daily_calls():
  nonlocal profile,gw_checked
  rows=[]
  for callback in (activities.run_challenge_dailies,activities.run_arena_daily,activities.run_coliseum_daily,activities.run_galactic_war_daily):
   if callback is activities.run_challenge_dailies:profile,extra=smart_preflight.challenge_dailies(session,profile)
   else:profile,extra=callback(session,profile=profile) if callback is activities.run_galactic_war_daily else callback(session)
   rows+=extra
   if callback is activities.run_galactic_war_daily:
    import galactic_war_unlock
    gw_checked=(profile.get('level'),galactic_war_unlock.availability(session,profile)['state'])
   if any(r.get('status')=='unverified' for r in extra):break
  return profile,dict(results=rows)
 def activate_quest_prerequisites(label):
  import unlocks
  caps={1:upgrade_allowance(),19:ship_allowance()}
  activation_profile=dict(profile,currencies=[dict(c,quantity=min(c['quantity'],caps[c['type']])) if c['type'] in caps else c for c in profile.get('currencies',[])])
  required=objectives.unlock_targets(session._initial,activation_profile)
  if unlocks.unlock_quote(session._initial,activation_profile,bases=required)['count']:
   stage(label,lambda:unlocks.unlock_available(session,op.observe,bases=required,credit_limit=upgrade_allowance(),ship_credit_limit=ship_allowance()))
  return details.get(label,{}).get('unlocked',0)
 # The user's selected daily energy purchases are the first mutation phase,
 # even above capacity. Defer queued live controls until this quota completes.
 stage('Daily energy purchase quota',lambda:smart_preflight.energy_quota(session,profile,allowance(),op.observe,conquest_budget=budget*share//100),controls=False)
 daily_checked_state=None
 if not error and 'dailies' in steps:stage('Daily resource objectives',lambda:(lambda v:(v[0],dict(results=v[1])))(activities.run_resource_dailies(session)))
 if not error and 'dailies' in steps:prepare_galactic_war('Galactic War unlock prerequisites')
 if not error and 'dailies' in steps:stage('Daily battles and Galactic War',daily_calls)
 if not error and 'dailies' in steps:stage('Daily reward claims',lambda:smart_preflight.claim_dailies(session,profile))
 if 'dailies' in steps:daily_checked_state=smart_preflight.daily_state(profile)
 if not error and 'manageMods' in steps:stage('Stored and mailbox mods',lambda:modmanage.run(session,{},op.observe))
 if not error and 'free' in steps:stage('Free rewards and inbox',lambda:free_rewards.claim_all_free(session))
 if not error and 'quests' in steps and challenge_quests.targets(session._initial,profile['serverTime']):stage('Exact challenge quest tiers',lambda:challenge_quests.run(session,{},op.observe,enrich_result=False))
 if not error and 'quests' in steps and 'arena' not in steps and arena.quest_run_needed(session,profile):stage('Required free Arena quest battles',lambda:arena.run(session,dict(maxBattles=5,questOnly=True),op.observe))
 if not error and auto:stage('Owned Lightspeed tokens',lambda:lightspeed.run(session,dict(legendGoal=goal),op.observe))
 if not error and auto and 'quests' in steps:stage('Owned-material Era level quests',lambda:questera.run(session,{},op.observe))
 if not error and auto and 'quests' in steps:stage('Owned-material training lessons',lambda:questtraining.run(session,dict(creditLimit=upgrade_allowance()),op.observe))
 if not error and auto and 'quests' in steps:stage('Owned-shard promotion lessons',lambda:questpromotions.run(session,{},op.observe))
 if not error and auto and not goal and 'quests' in steps and questgear.ready_investment(session._initial,profile,upgrade_allowance()):
  stage('Owned-material gear investments',lambda:questgear.run_investments(session,dict(creditLimit=upgrade_allowance()),op.observe))
 # Campaign unlocks come before repeated quest battles or optional farms.
 # Each alt uses its own native star ratings; low-level SIMs yield back to
 # the clear queue after a level-up instead of draining energy until level 85.
 if not error and 'campaigns' in steps:stage('Campaign three-star clears',lambda:campaigns.priority_run(session,dict(crystalLimit=allowance(),maxBattles=1000,maxSims=1000),op.observe))
 campaign_checked_state=campaign_state()
 campaign_changes=details.get('Campaign three-star clears',{})
 if not error and (campaign_changes.get('sims') or campaign_changes.get('battlesStarted')) and ('free' in steps or 'quests' in steps):
  stage('Campaign unlock reward pickup',lambda:free_rewards.claim_all_free(session))
 quests_completed_first=False
 if not error and 'quests' in steps and questdonations.plans(session._initial,profile):
  stage('Surplus-gear donation quests',lambda:questdonations.run(session,{},op.observe))
 if not error and auto and 'quests' in steps:activate_quest_prerequisites('Activate owned-shard quest prerequisites')
 if not error and 'quests' in steps:stage('Available quest combat conditions',lambda:questcombat.run(session,dict(maxBattles=100 if repeat_combat else 1,crystalLimit=allowance()),op.observe))
 if not error and 'quests' in steps and prioritize_quests:
  from questcomplete import run as complete_quests
  stage('Quest-first completion',lambda:complete_quests(session,dict(crystalLimit=allowance(),creditLimit=0,autoUpgrades=False,autoResources=False,prioritizeQuests=True,repeatCombat=repeat_combat,legendGoal=goal,maxPasses=3),op.observe))
  quests_completed_first=True
  if not error and auto and (goal or 'quests' in steps):
   credit_cap=upgrade_allowance()
   credit_cap=max(0,credit_cap-(modquests.credit_reserve(session._initial,profile) if resources and 'quests' in steps else 0))
   stage('Apply available objective upgrades',lambda:upgrades.run(session,dict(legendGoal=goal or 'QUESTS',creditLimit=credit_cap),op.observe))
   if not error and 'quests' in steps:
    stage('Quest progress after upgrades',lambda:complete_quests(session,dict(crystalLimit=allowance(),creditLimit=0,autoUpgrades=False,autoResources=False,prioritizeQuests=True,repeatCombat=repeat_combat,legendGoal=goal,maxPasses=3),op.observe))
 if not error and resources and 'quests' in steps:
  stage('Data-card quests',lambda:questpacks.run(session,dict(maxCards=100 if repeat_combat else 1),op.observe))
 if not error and resources and 'quests' in steps:
  stage('Shipment purchase quests',lambda:questshipments.run(session,dict(creditLimit=max(0,farming.balance(profile,1)-modquests.credit_reserve(session._initial,profile))),op.observe))
 if not error and resources and 'quests' in steps and queststores.plans(session._initial,profile):
  stage('Guild Store spending quests',lambda:queststores.run(session,{},op.observe))
 if not error and auto and (goal or 'quests' in steps) and (not prioritize_quests or energy_refills.current() is not None):
  if resources:
   needed=objective_resources.needs(session._initial,profile,goal,include_quests='quests' in steps)
   stage('Objective scavenger materials',lambda:scavenger.run(session,needed,op.observe))
   if not error and needed:stage('Required objective shipments',lambda:shop.buy(session,dict(limits=objective_resources.limits(profile,energy_refills.shopping_allowance(allowance()))),op.observe,needs=objective_resources.needs(session._initial,profile,goal,include_scrap_inputs=True,include_quests='quests' in steps)))
  if not error and not goal and 'quests' in steps and questgear.ready_investment(session._initial,profile,upgrade_allowance()):
   stage('Gear investments after resource preparation',lambda:questgear.run_investments(session,dict(creditLimit=upgrade_allowance()),op.observe))
  if auto and not error:stage('Legend prerequisite upgrades',lambda:upgrades.run(session,dict(legendGoal=goal or 'QUESTS',creditLimit=max(0,upgrade_allowance()-(modquests.credit_reserve(session._initial,profile) if 'quests' in steps else 0))),op.observe))
 if not error and auto and 'quests' in steps:stage('Ship quest upgrades',lambda:fleet.quest_upgrades(session,dict(shipCreditLimit=ship_allowance()),op.observe))
 if not error and auto and 'quests' in steps:
  used_credits=sum(result.get('creditsSpent',0) for result in details.values() if isinstance(result,dict))
  stage('Ability-rank quest upgrades',lambda:questskills.run(session,dict(creditLimit=max(0,min(farming.balance(profile,1),upgrade_limit-used_credits)-modquests.credit_reserve(session._initial,profile))),op.observe))
 if not error and auto and 'quests' in steps:
  used_credits=sum(result.get('creditsSpent',0) for result in details.values() if isinstance(result,dict))
  stage('Gear action quests',lambda:questgear.run(session,dict(creditLimit=max(0,min(farming.balance(profile,1),upgrade_limit-used_credits)-modquests.credit_reserve(session._initial,profile))),op.observe))
 if not error and auto and 'quests' in steps:
  used_credits=sum(result.get('creditsSpent',0) for result in details.values() if isinstance(result,dict))
  stage('Owned-shard collection quests',lambda:questcollection.run(session,dict(creditLimit=max(0,min(farming.balance(profile,1),upgrade_limit-used_credits)-modquests.credit_reserve(session._initial,profile)),shipCreditLimit=ship_allowance()),op.observe))
  if not error and details.get('Owned-shard collection quests',{}).get('unlocked'):
   stage('Training newly unlocked quest characters',lambda:questtraining.run(session,dict(creditLimit=upgrade_allowance()),op.observe))
   if not error:stage('Promoting newly unlocked quest characters',lambda:questpromotions.run(session,{},op.observe))
   from questcomplete import run as complete_quests
   stage('Quest progress after collection',lambda:complete_quests(session,dict(crystalLimit=allowance(),creditLimit=0,autoUpgrades=False,autoResources=False,autoFarming=False,prioritizeQuests=True,repeatCombat=repeat_combat,legendGoal=goal,maxPasses=3),op.observe))
 # Quest XP and newly acquired/upgraded units can open modes or make a squad
 # eligible after the initial scan. Resume before optional farming consumes
 # the remaining energy, with the same account's remaining run limits.
 if not error and 'campaigns' in steps and campaign_state()!=campaign_checked_state:
  previous=details.get('Campaign three-star clears',{});battles_left=max(0,1000-previous.get('battlesStarted',0));sims_left=max(0,1000-previous.get('sims',0))
  if battles_left and sims_left:
   stage('Campaign clears after quest and roster progress',lambda:campaigns.priority_run(session,dict(crystalLimit=allowance(),maxBattles=battles_left,maxSims=sims_left),op.observe))
 if not error and 'ships' in steps and not (resources and goal):
  fleet_limits=dict(limits);fleet_limits['2']=min(fleet_limits.get('2',0),energy_refills.shopping_allowance(allowance()))
  stage('Ship blueprints and upgrades',lambda:fleet.run(session,dict(shipCreditLimit=ship_allowance(),shopLimits=fleet_limits),op.observe))
 if not error and 'coliseum' in steps:stage('Coliseum quest attempts',lambda:coliseum.run(session,dict(maxBattles=10),op.observe))
 if not error and 'events' in steps:stage('Eligible events',lambda:events.run_events(session,authentic_only=False))
 if not error and auto and 'events' in steps:
  import journeys,unlocks
  journey_bases={g['unit'] for g in journeys.DATA['guides']}
  if unlocks.unlock_quote(session._initial,profile,journey_bases)['count']:
   stage('Activate earned Journey heroes',lambda:unlocks.unlock_available(session,op.observe,bases=journey_bases,credit_limit=upgrade_allowance(),ship_credit_limit=ship_allowance()))
 if not error and 'eraArena' in steps:stage('Era Arena free attempts',lambda:era_arena.run(session,dict(maxBattles=5),op.observe))
 if not error and 'arena' in steps:stage('Squad and Fleet Arena',lambda:arena.run(session,dict(maxBattles=5),op.observe))
 if not error and goal and (not prioritize_quests or energy_refills.current() is not None):
  plan,candidates=legends.priorities(session._initial,profile,goal);details['Galactic Legend goal']=dict(results=[dict(activity=r['name'],status='complete' if r['met'] else r['next'],reason=f"{r['current']} / {r['target']} {r['kind']}") for r in plan['requirements']])
  # Goal farming takes priority over generic farming and Conquest crystal refills.
  burst_handled=False
  if auto_farming and native_burst_limit>1:
   burst_nodes=[];burst_bases=set()
   for kind in (1,3,5,6):
    node=next((n for n in candidates if n['energyType']==kind and n['base'] not in burst_bases),None)
    if node:burst_nodes.append(node['id']);burst_bases.add(node['base'])
   if len(burst_nodes)>1:
    burst_handled=True
    stage('Legend prerequisite shard bursts',lambda:farming.run_multi(session,dict(nodeIds=burst_nodes,crystalLimit=allowance(),maxSimsPerNode=100,nativeSimBurstLimit=native_burst_limit),op.observe,still_needed=lambda initial,confirmed:{n['id'] for n in legends.priorities(initial,confirmed,goal)[1]}))
    if not error:plan,candidates=legends.priorities(session._initial,profile,goal)
  for kind in (() if not auto_farming or burst_handled else (1,3,5,6)):
   node=next((n for n in candidates if n['energyType']==kind),None)
   if not node:continue
   stage('Legend prerequisite: '+node['unit'],lambda node=node:farming.run(session,dict(nodeId=node['id'],crystalLimit=allowance(),maxSims=100),op.observe))
   if error:break
  results.append(dict(activity=plan['name']+' goal',status='unlocked' if plan['unlocked'] else 'in progress',reason=f"{plan['met']} / {plan['total']} prerequisites met. Remaining upgrades and locked journey tiers are shown in the goal panel."))
 if not error and auto_farming and resources and (goal or 'quests' in steps) and (not prioritize_quests or energy_refills.current() is not None):
  stage('Required materials farming',lambda:objective_resources.farm(session,goal,allowance(),op.observe,include_quests='quests' in steps))
  if not error:stage('Objective scavenger after farming',lambda:scavenger.run(session,objective_resources.needs(session._initial,profile,goal,include_quests='quests' in steps),op.observe))
  if not error and auto and not goal and 'quests' in steps and questgear.ready_investment(session._initial,profile,upgrade_allowance()):
   stage('Gear investments after farming',lambda:questgear.run_investments(session,dict(creditLimit=upgrade_allowance()),op.observe))
  acquired=activate_quest_prerequisites('Activate quest characters after farming') if not error and auto and not goal and 'quests' in steps else 0
  if not error and auto:stage('Apply acquired objective upgrades',lambda:upgrades.run(session,dict(legendGoal=goal or 'QUESTS',creditLimit=max(0,upgrade_allowance()-(modquests.credit_reserve(session._initial,profile) if 'quests' in steps else 0))),op.observe))
  if not error and acquired:
   stage('Quest combat after character activation',lambda:questcombat.run(session,dict(maxBattles=100 if repeat_combat else 1,crystalLimit=allowance()),op.observe))
 if not error and auto and 'quests' in steps:stage('Mod enhancement quests',lambda:questmodlevels.run(session,dict(creditLimit=max(0,min(farming.balance(profile,1),upgrade_limit-sum(r.get('creditsSpent',0) for r in details.values() if isinstance(r,dict)))-modquests.credit_reserve(session._initial,profile))),op.observe,enrich_result=False))
 if not error and auto and 'quests' in steps:stage('Mod slicing quest upgrades',lambda:modquests.run(session,dict(creditLimit=max(0,upgrade_limit-sum(r.get('creditsSpent',0) for r in details.values() if isinstance(r,dict)))),op.observe))
 if not error and 'conquest' in steps:
  conquest_spent=details.get('Daily energy purchase quota',{}).get('conquestCrystalsSpent',0)
  conquest_budget=min(allowance(),max(0,budget*share//100-conquest_spent))
  availability=conquest.smart_availability(session,profile)
  if availability['available']:
   stage('Conquest',lambda:conquest.execute(session,dict(crystalLimit=conquest_budget,maxBattles=500),op.observe,'run'))
  else:
   reason=availability['reason']
   stage('Conquest',lambda:(profile,dict(results=[dict(activity='Conquest',status='skipped',reason=reason)])))
 if not error and auto_farming and 'farming' in steps and payload.get('farmNode') and (not (prioritize_quests and 'quests' in steps) or energy_refills.current() is not None):
  stage('Selected farming target',lambda:farming.run(session,dict(nodeId=payload['farmNode'],crystalLimit=allowance(),maxSims=1000),op.observe))
 elif not error and 'farming' in steps and prioritize_quests and 'quests' in steps and energy_refills.current() is None:results.append(dict(activity='Selected farming target',status='skipped',reason='Quest priority is enabled; farming is disabled for this run'))
 elif not error and 'farming' in steps:results.append(dict(activity='Selected farming target',status='skipped' if not auto_farming else 'not configured',reason='Energy farming is disabled for this run' if not auto_farming else 'Choose a cleared node under Farming'))
 if not error and 'shop' in steps and not (prioritize_quests and 'quests' in steps):
  fleet_spend=details.get('Ship blueprints and upgrades',{}).get('spent',{})
  shop_limits={k:max(0,v-fleet_spend.get(int(k),fleet_spend.get(str(k),0))) for k,v in limits.items()};shop_limits['2']=min(shop_limits.get('2',0),energy_refills.shopping_allowance(allowance()))
  stage('Shop purchases',lambda:shop.buy(session,dict(limits=objective_resources.limits(profile,energy_refills.shopping_allowance(allowance()))),op.observe,needs=objective_resources.needs(session._initial,profile,goal,include_scrap_inputs=True,include_quests='quests' in steps)) if resources else shop.buy(session,dict(limits=shop_limits),op.observe))
 elif not error and 'shop' in steps and prioritize_quests and 'quests' in steps:results.append(dict(activity='Shop purchases',status='skipped',reason='Quest priority is enabled; optional purchases are disabled for this run'))
 if not error and 'mods' in steps:stage('Five-dot mod farming',lambda:modfarm.run(session,dict(crystalLimit=allowance(),maxSims=120),op.observe))
 if not error and 'datacrons' in steps:stage('Owned-resource Datacron upgrades',lambda:datacrons.run(session,{},op.observe))
 if not error and 'raids' in steps:
  stage('Earned raid rewards',lambda:guild.claim_rewards(session,{},op.observe))
  results.append(dict(activity='Raid battles and guild deployments',status='manual review required',reason='Raid battles are not implemented. Territory deployments require a reviewed guild target and roster.'))
 # Full free/quest rewards follow the energy and daily preflight. Repeat
 # only for a quest run, where later work may have made new rewards ready.
 if not error and 'quests' in steps:stage('Final reward pickup',lambda:free_rewards.claim_all_free(session))
 if not error and 'quests' in steps and not quests_completed_first:
  from questcomplete import run as complete_quests
  stage('Quests and achievements',lambda:complete_quests(session,dict(crystalLimit=allowance(),creditLimit=0 if prioritize_quests else upgrade_allowance(),autoUpgrades=auto,autoResources=resources and not prioritize_quests,autoFarming=auto_farming and not prioritize_quests,prioritizeQuests=prioritize_quests,repeatCombat=repeat_combat,legendGoal=goal,maxPasses=3),op.observe))
  pending_objectives=[o for o in objectives.overview(session._initial,profile['serverTime']) if not o['claimed']]
  results.append(dict(activity='Unfinished quests and achievements',status='incomplete' if pending_objectives else 'finished',reason=f'{len(pending_objectives)} objectives still need progress. See the objective checklist for requirements.'))
 # Later quest claims can confirm a new level/native War after the daily pass.
 # Recheck only that changed prerequisite, not all dailies or a snapshot loop.
 if not error and 'dailies' in steps and gw_checked and gw_checked[1]!='available':
  import galactic_war_unlock
  if profile.get('level')!=gw_checked[0] or galactic_war_unlock.availability(session,profile)['state']=='available':
   prepare_galactic_war('Galactic War unlock after quest progress')
   if not error and galactic_war_unlock.availability(session,profile)['state']=='available':stage('Newly unlocked Galactic War',lambda:(lambda v:(v[0],dict(results=v[1])))(activities.run_galactic_war_daily(session,profile=profile)))
 # Claim only newly ready daily rewards after confirmed state changes. Never
 # replay all daily battles/resources just because another stage completed.
 if not error and 'dailies' in steps and smart_preflight.daily_state(profile)!=daily_checked_state and smart_preflight.ready_daily(profile):stage('Newly completed daily reward claims',lambda:smart_preflight.claim_dailies(session,profile))
 pending=[d.get('description') or d.get('name') or d.get('id','Unknown daily') for d in profile.get('dailies',[]) if not d.get('claimed')]
 if pending:results.append(dict(activity='Remaining dailies',status='incomplete',reason='; '.join(pending)))
 if not error and 'gac' in steps:stage('Grand Arena',lambda:grand_arena.run(session,{},op.observe))
 if not error and 'tb' in steps:stage('Territory Battles deployment',lambda:territory.auto_deploy_tb(session,{},op.observe))
 return profile,dict(results=results,details=details,crystalsSpent=spent,crystalLimit=budget,running=False,error=error,**totals.snapshot())
