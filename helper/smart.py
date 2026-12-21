import refill_policy
"""Sequential account routines with one shared crystal allowance and visible blocked steps."""
import gzip,json,copy
from pathlib import Path
from protocol import decode,first,text,account_snapshot
import smart_snapshot,smart_daily_unlocks,event_first_clears
SNAPSHOT_POLICY="start-end-v2"
import activities,events,free_rewards,conquest,farming,shop,guild
import legends
import upgrades,campaigns,arena,objectives,questcombat
import fleet,coliseum,era_arena
import objective_resources,scavenger
import modquests,questmodlevels,questshipments,queststores,questdonations,questcollection,questskills,questgear,modfarm,modmanage,datacrons,lightspeed,questpacks,questera,questtraining,questpromotions
import territory,grand_arena
import territory_war_enrollment
import operation_progress as op
import operation_log,energy_refills
import job_control,smart_task_failures as task_failures
from rewards import RewardTotals
with gzip.open(Path(__file__).with_name('relic-targets.json.gz'),'rt',encoding='utf8') as f:RELICS=json.load(f)
STEPS=['free','quests','dailies','arena','campaigns','events','conquest','relics','farming','shop','raids','ships','coliseum','eraArena','tb','gac','mods','datacrons','manageMods']

def planned_stages(steps,auto,resources,goal,farm_node):
 """Upper bound: unnecessary shipment/farming steps can be skipped."""
 n=sum(s in steps for s in ('free','quests','dailies','coliseum','events','eraArena','arena','conquest','campaigns','shop','raids','tb','gac','mods','datacrons','manageMods'))
 n+=int('ships' in steps and not(resources and goal))
 if auto and (goal or 'quests' in steps):n+=1
 if auto and (goal or 'quests' in steps):n+=1+2*resources
 if auto and 'quests' in steps:n+=15
 if goal and not resources:n+=4
 if resources and (goal or 'quests' in steps):n+=3
 if resources and 'quests' in steps:n+=3
 n+=int('farming' in steps and bool(farm_node))+int('dailies' in steps)+int('free' in steps or 'quests' in steps)+2*int('quests' in steps)
 n+=int('campaigns' in steps and ('free' in steps or 'quests' in steps))
 n+=int('campaigns' in steps and ('quests' in steps or auto))
 return max(1,n)

def relic_plan(initial,profile,*,nodes=None,offers=None):
 # Full enrichment already built these time-sensitive views for this exact
 # snapshot. Reuse them only when explicitly supplied by that caller.
 if nodes is None:nodes=farming.nodes(initial,profile)
 if offers is None:offers=shop.offers(initial,profile)
 materials={text(decode(r),1):first(decode(r),2) for r in decode(first(initial,5,b'')).get(5,[])};rows=[]
 for target in RELICS:
  matches=[n for n in nodes if target['name'] in farming.DROPS.get(n['id'],[]) and not n['blocked']]
  rows.append(dict(**target,owned=materials.get(target['id'],0),nodes=[dict(id=n['id'],cost=n['cost'],energyType=n['energyType'],name=n['name']) for n in sorted(matches,key=lambda n:(n['cost'],n['id']))],shopOffers=sum(o.get('iconId')==target['id'] for o in offers),source='Cleared farming node' if matches else 'No direct cleared farming node; check earned event/raid rewards, shop or scavenger conversion'))
 return rows

@energy_refills.configured
@smart_snapshot.tracked(end_only=True)
@task_failures.scoped
@task_failures.planning
def run(session,payload,progress):
 if set(payload)-({'steps','crystalLimit','dailyCrystalSpendingOnly','shopLimits','farmNode','relicStock','conquestShare','legendGoal','autoUpgrades','upgradeCreditLimit','shipCreditLimit','autoResources','autoFarming','prioritizeQuests','repeatQuestCombat'}|energy_refills.KEYS):raise ValueError('Unknown Smart complete setting')
 daily_crystals_only=payload.get('dailyCrystalSpendingOnly',False)
 if type(daily_crystals_only)!=bool:raise ValueError('Invalid daily-only crystal spending setting')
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
 local_snapshot=getattr(session,'_smart_snapshot',None)
 if local_snapshot is not None:local_snapshot.daily_completion_requested=getattr(local_snapshot,'daily_completion_requested',False) or 'dailies' in steps
 if local_snapshot is not None:local_snapshot.event_clear_selected=getattr(local_snapshot,'event_clear_selected',False) or 'events' in steps
 if local_snapshot is not None and not hasattr(local_snapshot,'coliseum_selected'):local_snapshot.coliseum_selected='coliseum' in steps
 if resources:
  if 'shipCreditLimit' not in payload:ship_limit=farming.balance(profile,19)
  limits={**objective_resources.limits(profile,budget),**limits}
 if auto and resources and 'upgradeCreditLimit' not in payload:upgrade_limit=farming.balance(profile,1)
 spent=0;results=[];details={};totals=RewardTotals();error=None;failures=[];attention_errors=[];quarantined_tasks=[]
 failure_run=session._smart_task_failure_run;failure_owner=object()
 failure_run.continue_after_attention=True
 if local_snapshot is not None:local_snapshot.continue_after_attention=True
 if profile.get('level',85)<85 and any(step in steps for step in ('quests','campaigns')):
  if budget==0:operation_log.emit('Player-level energy refills disabled · this run has a crystal limit of 0')
  if not auto:
   results.append(dict(activity='Owned-material character upgrades',status='skipped',reason='Apply upgrades is disabled; credits and training materials will not be used for character upgrades'))
   operation_log.emit('Character upgrades skipped · enable Apply upgrades to use owned credits and training materials')
 def emit(current=None):
  report=dict(results=list(results),details=dict(details),current=current,crystalsSpent=spent,crystalLimit=budget,running=True,error=error,**task_failures.reporting(failures,error),**totals.snapshot())
  tracker=getattr(session,'_smart_snapshot',None)
  # Completed detail rows are retained, not mutated by later stages. Keep this
  # fresh public report; only the exceptional reset finish needs a deep copy.
  if tracker is not None and tracker.end_only:tracker.run_report=report
  progress(report)
 def observe(value):failure_run.observe(value,failure_owner);op.observe(value)
 def allowance():return 0 if daily_crystals_only else min(max(0,budget-spent),farming.balance(profile,2))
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
 held_guild=decode(first(getattr(session,'_initial',{}),40,b''))
 guild_signup='tb' in steps and bool(text(decode(first(held_guild,1,b'')),1))
 stage_index=0;stage_total=planned_stages(steps,auto,resources,goal,payload.get('farmNode'))+int(guild_signup)
 def stage(label,callback,key=None,read_only=False):
  nonlocal stage_index,error
  job_control.checkpoint()
  key='smart:'+(key or label)
  if failure_run.quarantined and not read_only:
   row=dict(activity=label,status='skipped',reason='Account values await the final update; continuing the scan')
   results.append(row);details[label]=dict(results=[row],skipped=True);quarantined_tasks.append(label)
   operation_log.emit('Skipped: '+label+' · awaiting final account update','warning')
   stage_index+=1;emit(label);return
  if key in failure_run.failed:
   diagnostic=failure_run.failed[key]
   if diagnostic not in failures:failures.append(diagnostic)
   results.append(dict(activity=label,status='blocked',reason='This task failed earlier in this run; not retried'))
   stage_index+=1;emit(label);return
  with op.stage(label,stage_index,max(stage_total,stage_index+1)),failure_run.task(key,failure_owner) as frame:_stage(label,callback,frame)
  if error:
   if spent>budget:failure_run.quarantined=True
   if failure_run.quarantined:attention_errors.append(error)
   if not any(row.get('activity')==label for row in failures):
    failures.append(dict(activity=label,status='skipped',reason=error,recoverable=True,failurePolicy='skip-task'))
   error=None
   emit('Skipped task · '+label)
  stage_index+=1
 def _stage(label,callback,frame):
  nonlocal profile,spent,error
  before=farming.balance(profile,2);result=None;emit(label)
  try:
   value=callback();profile,result=value[:2];result=dict(result);details[label]=result
   if len(value)>2:details[label+' reward claims']=value[2]
   reported=result.get('crystalsSpent',result.get('spent',0))
   if isinstance(reported,dict):reported=reported.get(2,reported.get('2',0))
   debit=max(0,before-farming.balance(profile,2),getattr(getattr(session,'_smart_snapshot',None),'crystals_spent',0)-frame.get('crystalDebitsBefore',0));spent+=max(debit,reported if isinstance(reported,int) else 0)
   previous_receipts=totals.receipts;totals.restore(result);totals.receipts+=previous_receipts;frame['accounted']=True
   uncertain=bool(result.get('costUnconfirmed') or result.get('spendingUncertain') or 'crystalsSpent' in result and result['crystalsSpent'] is None or any(r.get('status')=='unverified' for r in result.get('results',[])))
   held=getattr(session,'_smart_snapshot',None)
   if result.get('accountUnavailable') or (uncertain or result.get('reconciliationNeeded')) and (held is None or not held.valid):failure_run.quarantined=True
   nested=result.get('stageFailures',[])
   observed=None
   if (result.get('error') or uncertain) and frame['failure'] is not None and not nested:
    observed=failure_run.describe(label,frame['failure'],frame);nested=[observed]
    result.update(stageFailures=nested,completedWithErrors=True,accountUnavailable=observed['accountUnavailable'],reconciliationNeeded=observed['reconciliationNeeded'],spendingUncertain=observed['spendingUncertain'])
    result.update({k:v for k,v in observed.items() if k not in ('activity','status','reason')})
   failures.extend(f for f in nested if f not in failures)
   local_snapshot=getattr(session,'_smart_snapshot',None)
   if local_snapshot is not None and local_snapshot.end_only and not local_snapshot.valid:
    error=local_snapshot.stop_reason or 'Local state needs the final account update'
    raise smart_snapshot.LocalStateUnavailable(error)
   problem=result.get('error');results.append(dict(activity=label,status='needs attention' if problem or uncertain or result.get('completedWithErrors') else 'finished',reason=problem or ('Some tasks failed; see stageFailures' if nested else None)))
   if observed and (observed['recoverable'] or observed['accountUnavailable']):
    if observed['accountUnavailable']:error=observed['reason']
   elif problem and label=='Free rewards and inbox' and problem.startswith('A request could not be confirmed.') and not uncertain:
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
     failure_run.quarantined=True
   elif uncertain or problem and any(t in problem.lower() for t in ('could not be confirmed','did not match','session','without retrying')):error=problem or 'An action could not be verified; stopped before more spending'
   if problem and failure_run.writes!=frame['writes'] and not result.get('reconciledAfterUnknownClaim'):error=error or 'A task with account mutations failed; reconcile before further mutations'
   if problem and failure_run.writes!=frame['writes'] and (held is None or not held.valid):failure_run.quarantined=True
   if result.get('accountUnavailable') or result.get('reconciliationNeeded'):error=problem or 'Account state requires reconciliation before further mutations'
   if spent>budget:error='Observed crystal spending exceeded the allowance; stopped for review'
   if result.get('completedWithErrors'):op.mark_stage_failed()
   if problem or uncertain:
    op.mark_stage_failed()
    if not nested:
     failures.append(dict(activity=label,status='failed',reason=problem or 'An action could not be verified',recoverable=False,failurePolicy='reconciliation-required' if error else 'reported-error',reconciliationNeeded=bool(error),spendingUncertain=bool(uncertain or error and failure_run.writes!=frame['writes'])))
    failure_run.failed[frame['key']]=nested[0] if nested else failures[-1]
    operation_log.emit(label+': '+(error or problem or 'An action could not be verified'),'warning')
  except Exception as failure:
   op.mark_stage_failed()
   held=getattr(session,'_smart_snapshot',None)
   if held is not None and held.profile is not None:profile=copy.deepcopy(held.profile)
   diagnostic=failure_run.describe(label,failure,frame);failures.append(diagnostic);failure_run.failed[frame['key']]=diagnostic
   if diagnostic.get('accountUnavailable') or (held is None or not held.valid) and not diagnostic['recoverable']:failure_run.quarantined=True
   # A task can publish confirmed partial receipts before a later read fails.
   partial=result if isinstance(result,dict) else frame['progress'];reported=partial.get('crystalsSpent',partial.get('spent',0))
   if isinstance(reported,dict):reported=reported.get(2,reported.get('2',0))
   if not frame.get('accounted'):
    spent+=max(0,before-farming.balance(profile,2),reported if type(reported) is int else 0,getattr(getattr(session,'_smart_snapshot',None),'crystals_spent',0)-frame.get('crystalDebitsBefore',0))
    previous_receipts=totals.receipts;totals.restore(partial);totals.receipts+=previous_receipts
   details[label]=dict(partial,results=[*partial.get('results',[]),diagnostic],error=diagnostic['reason'],**{k:v for k,v in diagnostic.items() if k not in ('activity','status','reason')})
   message=f"{label}: {diagnostic['reason']}; skipping this task and continuing"
   if not diagnostic['recoverable']:error=message
   if spent>budget:error='Observed crystal spending exceeded the allowance; stopped for review'
   operation_log.emit(message,'warning')
   results.append(dict(activity=label,status='failed',reason=message))
  emit(label)
 def daily_calls():
  nonlocal profile
  rows=[];daily_spent=0;daily_credits=0;daily_error=None;daily_totals=RewardTotals();daily_sims=0;daily_attention=[]
  def remaining_allowance():return min(max(0,budget-spent-daily_spent),farming.balance(profile,2))
  def remaining_credits():return max(0,min(farming.balance(profile,1),upgrade_limit-daily_credits-sum(r.get('creditsSpent',0) for r in details.values() if isinstance(r,dict))))
  def _run_daily(label,callback,simulation=False,upgrade=False,training_attempt=None):
   nonlocal profile,daily_spent,daily_credits,daily_error,daily_sims
   job_control.checkpoint();observe(dict(current='Dailies first · '+label,crystalsSpent=daily_spent,sims=daily_sims,running=True))
   before=farming.balance(profile,2);before_credits=farming.balance(profile,1);value=callback();profile,result=value[:2]
   if isinstance(result,list):result=dict(results=result)
   rejected=task_failures.training_rejection(result.get('rejection'))
   from daily_training_recovery import REJECTED_CODES
   blocked=bool(training_attempt is not None and training_attempt.rejected and rejected.get('serverCode') in REJECTED_CODES
                and rejected.get('unitFingerprint')==training_attempt.fingerprint and rejected.get('base')==training_attempt.base)
   if blocked:
    training_attempt.failure._training_rejection=rejected
    meaning='RECORDNOTFOUND' if rejected['serverCode']==32 else 'request rejected'
    rows.append(dict(activity=label,status='blocked candidate',reason=rejected['name']+' training: '+meaning+'; candidate excluded for this run',rejectedAction=rejected,creditsSpent=0))
   else:rows.extend(result.get('results',[]))
   reported=result.get('crystalsSpent',result.get('spent',0) if simulation else 0)
   daily_spent+=max(0,before-farming.balance(profile,2),reported if type(reported) is int else 0)
   if upgrade:daily_credits+=max(0,before_credits-farming.balance(profile,1),result.get('creditsSpent',0))
   daily_sims+=max(0,result.get('sims',sum(r.get('sims',0) for r in result.get('results',[]) if type(r.get('sims',0)) is int)))
   receipts=daily_totals.receipts;daily_totals.restore(result);daily_totals.receipts+=receipts
   tracker=getattr(session,'_smart_snapshot',None);resynced_claim=False
   if tracker is not None and tracker.end_only and not tracker.valid:
    if (tracker.stop_reason or '').startswith('ChallengeRpc.ClaimChallenge:'):
     try:
      profile=tracker.reconcile(final=True);tracker._resynced_final=True;resynced_claim=True
      result['error']=None;result['resyncedAfterClaim']=True
      for row in result.get('results',[]):
       if row.get('status')=='unverified':row.update(status='claimed',reason='Accepted claim confirmed by account resync')
      operation_log.emit('Challenge claim reply was not locally recognized; account resynced once and continuing','warning')
     except Exception:raise tracker.unavailable(tracker.stop_reason or 'Daily account values could not be updated locally')
    if tracker is not None and tracker.end_only and not tracker.valid:
     failure=tracker.unavailable(tracker.stop_reason or 'Daily account values could not be updated locally')
     if upgrade:
      rejected=task_failures.training_rejection(result.get('rejection'))
      if rejected:failure._training_rejection=rejected
     raise failure
   if blocked:
    operation_log.emit(rejected['name']+': daily training candidate unavailable; choosing a different owned candidate without another account snapshot','warning')
    return dict(result,error=None,blockedTrainingCandidate=rejected)
   if not resynced_claim and (result.get('error') or any(r.get('status')=='unverified' for r in result.get('results',[]))):
    uncertain=next((r.get('activity') or r.get('title') for r in result.get('results',[]) if r.get('status')=='unverified'),label)
    daily_error=result.get('error') or str(uncertain)+' could not be confirmed; stopped without retrying'
   if daily_spent>budget-spent:daily_error='Daily crystal spending exceeded the remaining run allowance'
   return result
  def record_daily_attention():
   nonlocal daily_error
   if daily_error:daily_attention.append(daily_error)
   daily_error=None
  def run_daily(label,callback,**options):
   nonlocal profile,daily_spent,daily_credits,daily_error
   before=farming.balance(profile,2);credits_before=farming.balance(profile,1)
   spent_before=daily_spent;credit_spent_before=daily_credits
   native_before=getattr(getattr(session,'_smart_snapshot',None),'crystals_spent',0)
   try:result=_run_daily(label,callback,**options)
   except Exception as failure:
    held=getattr(session,'_smart_snapshot',None)
    if held is not None and held.profile is not None:profile=copy.deepcopy(held.profile)
    daily_spent=max(daily_spent,spent_before+max(0,before-farming.balance(profile,2),getattr(held,'crystals_spent',0)-native_before))
    if options.get('upgrade'):daily_credits=max(daily_credits,credit_spent_before+max(0,credits_before-farming.balance(profile,1)))
    daily_error=task_failures.safe_cause(failure)
    rows.append(dict(activity=label,status='skipped',reason=daily_error+'; continuing with the next daily task',errorType=type(failure).__name__))
    operation_log.emit(label+': task skipped; continuing','warning')
    result=dict(error=daily_error,results=[],skipped=True)
   record_daily_attention()
   return result
  # Free cards, bonus energy and already-earned daily rewards belong to this
  # first phase; optional upgrades and achievement spending wait until later.
  run_daily('ready rewards and bonus energy',lambda:free_rewards.claim_all_free(session))
  if not daily_error and activities.remaining(profile,'open_pack'):
   quote=activities.bronzium_quote(session._initial,profile)
   count=min(100,activities.remaining(profile,'open_pack'),quote.get('cards',0)) if quote.get('available') else 0
   if count:
    run_daily('daily Data Card',lambda:activities.spend_ally_points(session,observe,previous=dict(budget=count*250)))
   else:rows.append(dict(activity='Daily Data Card',status='blocked',reason='No free card or verified ally-point Bronzium card is available'))
  # Low-level roster dailies are actions, not open-ended achievement goals.
  # Admit a single owned training step or already-owned gear slot at a time.
  for fragment,kind,label in (('train_character','level','Train a single character'),('slot_equipment','gear','Daily Character Gear slot')):
   record_daily_attention()
   from daily_training_recovery import scoped as training_scope,rejected_bases
   successes=0;maximum=min(10,activities.remaining(profile,fragment))
   for _ in range(maximum+(3 if kind=='level' else 0)):
    if successes>=maximum:break
    daily=activities.task(profile,fragment)
    if not daily or not activities.remaining(profile,fragment):break
    if not auto:
     rows.append(dict(activity=label,status='blocked',reason='Apply upgrades is disabled for this run'));break
    from events import UNITS
    choices=[]
    for unit in profile.get('roster',[]):
     if UNITS.get(unit['definition'],{}).get('type')!=1:continue
     if kind=='level' and unit['definition'] in rejected_bases(session):continue
     target=unit.get('level',1)+1 if kind=='level' else unit.get('gear',1)+1
     if kind=='level' and target>profile.get('level',0):continue
     req=dict(base=unit['definition'],name=unit['definition'],kind=kind,target=target)
     if kind=='gear':req.update(slotCounter=True,questCounter=dict(id=daily['id'],current=daily['current'],target=daily['target']))
     quoted=upgrades.quotes(session._initial,profile,'QUESTS',requirements=[req])
     allowed='training' if kind=='level' else 'gear-slot'
     for quote in quoted:
      if quote['kind']==allowed and quote['credits']<=remaining_credits():choices.append((quote['credits'],unit['definition'],req,quote))
    if not choices:
     reason='No eligible owned training droids or gear slot fits the remaining upgrade credit limit'
     if kind=='level' and rejected_bases(session):
      blocked=next(row['rejectedAction'] for row in reversed(rows) if row.get('rejectedAction'))
      daily_error='No eligible alternative daily training candidate remains after '+blocked['name']+' training to level '+str(blocked['target'])+' (RECORDNOTFOUND); stopped without retrying'
      reason=daily_error
     rows.append(dict(activity=label,status='blocked',reason=reason));break
    *_,req,quote=min(choices,key=lambda row:row[:2]);before_daily=activities.remaining(profile,fragment)
    callback=lambda:upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=remaining_credits()),observe,requirements=[req],max_actions=1,enrich_result=False,batch_actions=False)
    if kind=='level':
     with training_scope(session,quote,daily['id']) as attempt:outcome=run_daily(label,callback,upgrade=True,training_attempt=attempt)
     if outcome.get('blockedTrainingCandidate'):
      if len(rejected_bases(session))>=3:
       daily_error='Three distinct daily training candidates returned RECORDNOTFOUND; stopped without retrying';break
      continue
    else:outcome=run_daily(label,callback,upgrade=True)
    if activities.remaining(profile,fragment)>=before_daily:
     rows.append(dict(activity=label,status='blocked',reason='Daily counter did not advance; no further roster action attempted'))
     if kind=='level' and rejected_bases(session):daily_error=daily_error or 'Daily training counter did not advance; stopped without retrying'
     break
    successes+=1
  # The ordinary resource helper uses held energy only. Fill an outstanding
  # native daily target with bounded verified SIMs/refills, never an optional
  # material/gear objective or an arbitrary all-energy farming loop.
  record_daily_attention()
  for _ in range(150):
   targets=[dict(t,mode='energy') for t in activities.daily_energy_targets(profile)]
   scopes=(('complete_hard_mission',{'C01L','C01D'},5),('complete_light_mission',{'C01L'},None),('complete_character_mission',{'C01L','C01D','C01H'},None))
   for fragment,campaigns_scope,difficulty in scopes:
    daily=activities.task(profile,fragment)
    if daily and activities.remaining(profile,fragment):targets.insert(0,dict(id=daily['id'],remaining=activities.remaining(profile,fragment),types={1,5},mode='battles',campaigns=campaigns_scope,difficulty=difficulty))
   if not targets:break
   if farming.balance(profile,15)<=0:
    rows.append(dict(activity='Energy daily',status='blocked',reason='No SIM tickets remain'));break
   choices=[]
   for node in farming.nodes(session._initial,profile):
    if node.get('blocked'):continue
    mission=farming.MISSIONS.get(node['id'],{})
    target=next((t for t in sorted(targets,key=lambda t:(t['mode']=='energy',t['remaining'])) if node['energyType'] in t['types'] and (t['mode']=='energy' or mission.get('campaign') in t['campaigns'] and (t['difficulty'] is None or mission.get('difficulty')==t['difficulty']))),None)
    if not target:continue
    available=farming.energy(profile,node['energyType']);quote=node.get('refill')
    if available<node['cost'] and (not quote or quote['price']>remaining_allowance()):continue
    choices.append((available<node['cost'],quote['price'] if available<node['cost'] else 0,node['cost'],node['id'],node,target))
   if not choices:
    rows.append(dict(activity='Energy daily',status='blocked',reason='No cleared daily-energy route has enough energy or an allowed refill within the remaining crystal limit'));break
   *_,node,target=min(choices,key=lambda row:row[:4])
   maximum=min(20,(target['remaining']+node['cost']-1)//node['cost'] if target['mode']=='energy' else target['remaining'])
   outcome=run_daily('daily energy target',lambda:farming.run(session,dict(nodeId=node['id'],crystalLimit=remaining_allowance(),maxSims=maximum),observe,enrich_result=False),simulation=True)
   if not outcome.get('sims'):break
   after=next((d for d in profile.get('dailies',[]) if d['id']==target['id']),None)
   if not after or not after.get('claimed') and after['target']-after['current']>=target['remaining']:
    daily_error='Daily mission counter did not advance; stopped without retrying'
    rows.append(dict(activity='Daily mission target',status='unverified',reason=daily_error));break
  record_daily_attention()
  run_daily('shipments and remaining energy',lambda:activities.run_resource_dailies(session))
  run_daily('challenge battles',lambda:activities.run_challenge_dailies(session))
  # Era Arena also satisfies the either-Era-or-Fleet daily. Use only the
  # outstanding daily attempts here; the selected optional Arena stage may
  # use other free attempts after all dailies have had their first turn.
  era_needed=max([0]+[d['target']-d['current'] for d in profile.get('dailies',[]) if not d.get('claimed') and d['target']>d['current'] and 'era arena' in d.get('description','').lower()])
  if not daily_error and era_needed:run_daily('Era Arena daily',lambda:era_arena.daily(session,observe,crystal_limit=remaining_allowance()))
  def coliseum_daily(session):
   if 'coliseum' in steps:return coliseum.daily(session,auto_upgrades=auto,progress=observe,crystal_limit=remaining_allowance())
   return activities.run_coliseum_daily(session)
  for label,callback in (('Fleet Arena daily',activities.run_arena_daily),('Coliseum daily',coliseum_daily),('Galactic War daily',activities.run_galactic_war_daily)):
   run_daily(label,lambda callback=callback:callback(session))
  if not daily_error:run_daily('claim completed dailies',lambda:free_rewards.claim_all_free(session))
  return profile,dict(results=rows,crystalsSpent=daily_spent,creditsSpent=daily_credits,sims=daily_sims,error='; '.join(daily_attention) or daily_error,
                      blockedTrainingCandidates=[row['rejectedAction'] for row in rows if row.get('rejectedAction')],**daily_totals.snapshot())
 # Opt-in can close while long daily/quest work is running. This free signup
 # uses native event/map status and its exact phase deadline, then dailies keep
 # their priority over all other optional account mutations.
 if guild_signup:stage('Territory War signup',lambda:territory_war_enrollment.run(session,{},observe),key='territory-war-signup')
 daily_checked_level=profile.get('level',85)
 if not error and 'dailies' in steps:stage('Daily objectives first',daily_calls,key='daily-first')
 if not error and 'coliseum' in steps:
  def run_coliseum_with_fallback():
   pending=getattr(session,'_coliseum_pending',[])
   if pending and all(item.get('report',{}).get('verificationPending') and not item['report'].get('error') for item in pending):
    return profile,dict(results=[dict(activity='Coliseum score combat',status='waiting',
        reason='Daily participation was accepted; waiting for the final saved-account check')],battles=0,crystalsSpent=0,error=None)
   value=coliseum.run(session,dict(maxBattles=15,autoUpgrades=auto),observe)
   profile_now,report=value[:2]
   # Proper combat is preferred, but a metadata/segment qualification drift
   # occurs before BattleStart and therefore cannot have consumed an attempt.
   # Fall back to the proven native score-entry path instead of turning the
   # entire Smart run into a blocked account.
   if (isinstance(report,dict) and isinstance(report.get('error'),str)
       and report['error'].startswith('Coliseum combat preflight:')
       and not report.get('battles')):
    profile_now, fallback=coliseum.run(session,dict(maxBattles=1,properCombat=False),observe)
    fallback=dict(fallback);fallback['properCombatFallback']=True
    fallback.setdefault('results',[]).insert(0,dict(activity='Coliseum proper combat',status='fallback',
     reason='Current native metadata is not qualified; used the native score-entry route without consuming a prior attempt'))
    return profile_now,fallback
   return value
  stage('Coliseum free battles and Era upgrades',run_coliseum_with_fallback)
 if not error and 'manageMods' in steps:stage('Stored and mailbox mods',lambda:modmanage.run(session,{},observe))
 if not error and 'free' in steps and 'dailies' not in steps:stage('Free rewards and inbox',lambda:free_rewards.claim_all_free(session),key='free-rewards')
 if not error and auto and (goal or 'quests' in steps):stage('Owned Lightspeed tokens',lambda:lightspeed.run(session,dict(legendGoal=goal),observe))
 if not error and auto and 'quests' in steps:stage('Owned-material Era level quests',lambda:questera.run(session,{},observe))
 if not error and auto and 'quests' in steps:stage('Owned-material training lessons',lambda:questtraining.run(session,dict(creditLimit=upgrade_allowance()),observe))
 if not error and auto and 'quests' in steps:stage('Owned-shard promotion lessons',lambda:questpromotions.run(session,{},observe))
 if not error and auto and not goal and 'quests' in steps and questgear.ready_investment(session._initial,profile,upgrade_allowance()):
  stage('Owned-material gear investments',lambda:questgear.run_investments(session,dict(creditLimit=upgrade_allowance()),observe))
 # Campaign unlocks come before repeated quest battles or optional farms.
 # Each alt uses its own native star ratings; low-level SIMs yield back to
 # the clear queue after a level-up instead of draining energy until level 85.
 if not error and 'campaigns' in steps:stage('Campaign three-star clears',lambda:campaigns.priority_run(session,dict(crystalLimit=allowance(),maxBattles=1000,maxSims=0 if 'quests' in steps else 1000),observe),key='campaign-clears')
 campaign_checked_state=campaign_state()
 campaign_changes=details.get('Campaign three-star clears',{})
 if not error and (campaign_changes.get('sims') or campaign_changes.get('battlesStarted')) and ('free' in steps or 'quests' in steps):
  stage('Campaign unlock reward pickup',lambda:free_rewards.claim_all_free(session),key='free-rewards')
 quests_completed_first=False
 if not error and 'quests' in steps and questdonations.plans(session._initial,profile):
  stage('Surplus-gear donation quests',lambda:questdonations.run(session,{},observe))
 if not error and 'quests' in steps:stage('Available quest combat conditions',lambda:questcombat.run(session,dict(maxBattles=100 if repeat_combat else 1,crystalLimit=allowance()),observe))
 if not error and 'quests' in steps and prioritize_quests:
  from questcomplete import run as complete_quests
  stage('Quest-first completion',lambda:complete_quests(session,dict(crystalLimit=allowance(),creditLimit=0,autoUpgrades=False,autoResources=False,prioritizeQuests=True,repeatCombat=repeat_combat,legendGoal=goal,maxPasses=3),observe),key='quest-completion')
  quests_completed_first=True
  if not error and auto and (goal or 'quests' in steps):
   credit_cap=upgrade_allowance()
   credit_cap=max(0,credit_cap-(modquests.credit_reserve(session._initial,profile) if resources and 'quests' in steps else 0))
   stage('Apply available objective upgrades',lambda:upgrades.run(session,dict(legendGoal=goal or 'QUESTS',creditLimit=credit_cap),observe))
   if not error and 'quests' in steps:
    stage('Quest progress after upgrades',lambda:complete_quests(session,dict(crystalLimit=allowance(),creditLimit=0,autoUpgrades=False,autoResources=False,prioritizeQuests=True,repeatCombat=repeat_combat,legendGoal=goal,maxPasses=3),observe),key='quest-completion')
 if not error and resources and 'quests' in steps:
  stage('Data-card quests',lambda:questpacks.run(session,dict(maxCards=100 if repeat_combat else 1),observe))
 if not error and resources and 'quests' in steps:
  stage('Shipment purchase quests',lambda:questshipments.run(session,dict(creditLimit=max(0,farming.balance(profile,1)-modquests.credit_reserve(session._initial,profile))),observe))
 if not error and resources and 'quests' in steps and queststores.plans(session._initial,profile):
  stage('Guild Store spending quests',lambda:queststores.run(session,{},observe))
 if not error and auto and (goal or 'quests' in steps) and (not prioritize_quests or energy_refills.current() is not None):
  if resources:
   needed=objective_resources.needs(session._initial,profile,goal,include_quests='quests' in steps)
   stage('Objective scavenger materials',lambda:scavenger.run(session,needed,observe))
   if not error and needed:stage('Required objective shipments',lambda:shop.buy(session,dict(limits=objective_resources.limits(profile,energy_refills.shopping_allowance(allowance()))),observe,needs=objective_resources.needs(session._initial,profile,goal,include_scrap_inputs=True,include_quests='quests' in steps)))
  if not error and not goal and 'quests' in steps and questgear.ready_investment(session._initial,profile,upgrade_allowance()):
   stage('Gear investments after resource preparation',lambda:questgear.run_investments(session,dict(creditLimit=upgrade_allowance()),observe))
  if auto and not error:stage('Legend prerequisite upgrades',lambda:upgrades.run(session,dict(legendGoal=goal or 'QUESTS',creditLimit=max(0,upgrade_allowance()-(modquests.credit_reserve(session._initial,profile) if 'quests' in steps else 0))),observe))
 if not error and auto and 'quests' in steps:stage('Ship quest upgrades',lambda:fleet.quest_upgrades(session,dict(shipCreditLimit=ship_allowance()),observe))
 if not error and auto and 'quests' in steps:
  used_credits=sum(result.get('creditsSpent',0) for result in details.values() if isinstance(result,dict))
  stage('Ability-rank quest upgrades',lambda:questskills.run(session,dict(creditLimit=max(0,min(farming.balance(profile,1),upgrade_limit-used_credits)-modquests.credit_reserve(session._initial,profile))),observe))
 if not error and auto and 'quests' in steps:
  used_credits=sum(result.get('creditsSpent',0) for result in details.values() if isinstance(result,dict))
  stage('Gear action quests',lambda:questgear.run(session,dict(creditLimit=max(0,min(farming.balance(profile,1),upgrade_limit-used_credits)-modquests.credit_reserve(session._initial,profile))),observe))
 if not error and auto and 'quests' in steps:
  used_credits=sum(result.get('creditsSpent',0) for result in details.values() if isinstance(result,dict))
  stage('Owned-shard collection quests',lambda:questcollection.run(session,dict(creditLimit=max(0,min(farming.balance(profile,1),upgrade_limit-used_credits)-modquests.credit_reserve(session._initial,profile)),shipCreditLimit=ship_allowance()),observe))
  if not error and details.get('Owned-shard collection quests',{}).get('unlocked'):
   stage('Training newly unlocked quest characters',lambda:questtraining.run(session,dict(creditLimit=upgrade_allowance()),observe))
   if not error:stage('Promoting newly unlocked quest characters',lambda:questpromotions.run(session,{},observe))
   from questcomplete import run as complete_quests
   stage('Quest progress after collection',lambda:complete_quests(session,dict(crystalLimit=allowance(),creditLimit=0,autoUpgrades=False,autoResources=False,autoFarming=False,prioritizeQuests=True,repeatCombat=repeat_combat,legendGoal=goal,maxPasses=3),observe),key='quest-completion')
 # Quest XP and newly acquired/upgraded units can open modes or make a squad
 # eligible after the initial scan. Resume before optional farming consumes
 # the remaining energy, with the same account's remaining run limits.
 if not error and 'campaigns' in steps and (campaign_state()!=campaign_checked_state or 'quests' in steps and profile.get('level',85)<85):
  previous=details.get('Campaign three-star clears',{});battles_left=max(0,1000-previous.get('battlesStarted',0));sims_left=max(0,1000-previous.get('sims',0))
  if battles_left and sims_left:
   stage('Campaign clears after quest and roster progress',lambda:campaigns.priority_run(session,dict(crystalLimit=allowance(),maxBattles=battles_left,maxSims=sims_left),observe),key='campaign-clears')
 if not error and 'ships' in steps and not (resources and goal):
  fleet_limits=dict(limits);fleet_limits['2']=min(fleet_limits.get('2',0),energy_refills.shopping_allowance(allowance()))
  stage('Ship blueprints and upgrades',lambda:fleet.run(session,dict(shipCreditLimit=ship_allowance(),shopLimits=fleet_limits),observe))
 if not error and 'events' in steps and event_first_clears.pending(session):
  stage('Newly eligible free event first clears',lambda:event_first_clears.run(session,observe),key='event-first-clears')
 if not error and 'events' in steps:stage('Eligible events',lambda:events.run_events(session,authentic_only=True))
 if not error and 'eraArena' in steps:stage('Era Arena free attempts',lambda:era_arena.run(session,dict(maxBattles=5),observe))
 if not error and 'arena' in steps:stage('Squad and Fleet Arena',lambda:arena.run(session,dict(maxBattles=5),observe))
 if not error and goal and (not prioritize_quests or energy_refills.current() is not None):
  plan,candidates=legends.priorities(session._initial,profile,goal);details['Galactic Legend goal']=dict(results=[dict(activity=r['name'],status='complete' if r['met'] else r['next'],reason=f"{r['current']} / {r['target']} {r['kind']}") for r in plan['requirements']])
  # Goal farming takes priority over generic farming and Conquest crystal refills.
  for kind in (() if not auto_farming else (1,3,5,6)):
   node=next((n for n in candidates if n['energyType']==kind),None)
   if not node:continue
   stage('Legend prerequisite: '+node['unit'],lambda node=node:farming.run(session,dict(nodeId=node['id'],crystalLimit=allowance(),maxSims=100),observe))
   if error:break
  results.append(dict(activity=plan['name']+' goal',status='unlocked' if plan['unlocked'] else 'in progress',reason=f"{plan['met']} / {plan['total']} prerequisites met. Remaining upgrades and locked journey tiers are shown in the goal panel."))
 if not error and auto_farming and resources and (goal or 'quests' in steps) and (not prioritize_quests or energy_refills.current() is not None):
  stage('Required materials farming',lambda:objective_resources.farm(session,goal,allowance(),observe,include_quests='quests' in steps))
  if not error:stage('Objective scavenger after farming',lambda:scavenger.run(session,objective_resources.needs(session._initial,profile,goal,include_quests='quests' in steps),observe))
  if not error and auto and not goal and 'quests' in steps and questgear.ready_investment(session._initial,profile,upgrade_allowance()):
   stage('Gear investments after farming',lambda:questgear.run_investments(session,dict(creditLimit=upgrade_allowance()),observe))
  if not error and auto:stage('Apply acquired objective upgrades',lambda:upgrades.run(session,dict(legendGoal=goal or 'QUESTS',creditLimit=max(0,upgrade_allowance()-(modquests.credit_reserve(session._initial,profile) if 'quests' in steps else 0))),observe))
 if not error and auto and 'quests' in steps:stage('Mod enhancement quests',lambda:questmodlevels.run(session,dict(creditLimit=max(0,min(farming.balance(profile,1),upgrade_limit-sum(r.get('creditsSpent',0) for r in details.values() if isinstance(r,dict)))-modquests.credit_reserve(session._initial,profile))),observe,enrich_result=False))
 if not error and auto and 'quests' in steps:stage('Mod slicing quest upgrades',lambda:modquests.run(session,dict(creditLimit=max(0,upgrade_limit-sum(r.get('creditsSpent',0) for r in details.values() if isinstance(r,dict)))),observe))
 if not error and 'conquest' in steps:
  conquest_budget=min(allowance(),budget*share//100)
  def conquest_calls():
   availability=conquest.smart_availability(session,profile)
   if availability['available']:return conquest.execute(session,dict(crystalLimit=conquest_budget,maxBattles=500),observe,'run')
   return profile,dict(results=[dict(activity='Conquest',status='skipped',reason=availability['reason'])])
  stage('Conquest',conquest_calls)
 if not error and auto_farming and 'farming' in steps and payload.get('farmNode') and (not (prioritize_quests and 'quests' in steps) or energy_refills.current() is not None):
  stage('Selected farming target',lambda:farming.run(session,dict(nodeId=payload['farmNode'],crystalLimit=allowance(),maxSims=1000),observe))
 elif not error and 'farming' in steps and prioritize_quests and 'quests' in steps and energy_refills.current() is None:results.append(dict(activity='Selected farming target',status='skipped',reason='Quest priority is enabled; farming is disabled for this run'))
 elif not error and 'farming' in steps:results.append(dict(activity='Selected farming target',status='skipped' if not auto_farming else 'not configured',reason='Energy farming is disabled for this run' if not auto_farming else 'Choose a cleared node under Farming'))
 if not error and 'dailies' in steps and profile.get('level',85)>daily_checked_level:
  def unlocked_dailies():
   nonlocal profile
   profile=smart_daily_unlocks.refresh(session,daily_checked_level)
   return daily_calls()
  stage('Dailies unlocked by level progress',unlocked_dailies,key='daily-unlocks')
 if not error and 'dailies' in steps:stage('Final daily reward pickup',lambda:free_rewards.claim_all_free(session),key='free-rewards')
 if not error and 'shop' in steps and not (prioritize_quests and 'quests' in steps):
  fleet_spend=details.get('Ship blueprints and upgrades',{}).get('spent',{})
  shop_limits={k:max(0,v-fleet_spend.get(int(k),fleet_spend.get(str(k),0))) for k,v in limits.items()};shop_limits['2']=min(shop_limits.get('2',0),energy_refills.shopping_allowance(allowance()))
  stage('Shop purchases',lambda:shop.buy(session,dict(limits=objective_resources.limits(profile,energy_refills.shopping_allowance(allowance()))),observe,needs=objective_resources.needs(session._initial,profile,goal,include_scrap_inputs=True,include_quests='quests' in steps)) if resources else shop.buy(session,dict(limits=shop_limits),observe))
 elif not error and 'shop' in steps and prioritize_quests and 'quests' in steps:results.append(dict(activity='Shop purchases',status='skipped',reason='Quest priority is enabled; optional purchases are disabled for this run'))
 if not error and 'mods' in steps:stage('Five-dot mod farming',lambda:modfarm.run(session,dict(crystalLimit=allowance(),maxSims=120),observe))
 if not error and 'datacrons' in steps:stage('Owned-resource Datacron upgrades',lambda:datacrons.run(session,{},observe))
 if not error and 'raids' in steps:
  stage('Earned raid rewards',lambda:guild.claim_rewards(session,{},observe))
  results.append(dict(activity='Raid battles and guild deployments',status='manual review required',reason='Raid battles are not implemented. Territory deployments require a reviewed guild target and roster.'))
 # Free rewards were already attempted at the start. Repeat that endpoint
 # only for a quest run, where battles may have made new quest rewards ready.
 if not error and 'quests' in steps:stage('Final reward pickup',lambda:free_rewards.claim_all_free(session),key='free-rewards')
 if not error and 'quests' in steps and not quests_completed_first:
  from questcomplete import run as complete_quests
  stage('Quests and achievements',lambda:complete_quests(session,dict(crystalLimit=allowance(),creditLimit=0 if prioritize_quests else upgrade_allowance(),autoUpgrades=auto,autoResources=resources and not prioritize_quests,autoFarming=auto_farming and not prioritize_quests,prioritizeQuests=prioritize_quests,repeatCombat=repeat_combat,legendGoal=goal,maxPasses=3),observe),key='quest-completion')
  pending_objectives=[o for o in objectives.overview(session._initial,profile['serverTime']) if not o['claimed']]
  results.append(dict(activity='Unfinished quests and achievements',status='incomplete' if pending_objectives else 'finished',reason=f'{len(pending_objectives)} objectives still need progress. See the objective checklist for requirements.'))
 pending=[d['description'] for d in profile.get('dailies',[]) if not d.get('claimed')]
 if pending:results.append(dict(activity='Remaining dailies',status='incomplete',reason='; '.join(pending)))
 if not error and 'gac' in steps:stage('Grand Arena setup and attack quests',lambda:grand_arena.automatic(session,{},observe))
 if not error and 'tb' in steps:stage('Territory Battles deployment',lambda:territory.auto_deploy_tb(session,{},observe))
 error='; '.join(dict.fromkeys(attention_errors)) or error
 return profile,dict(results=results,details=details,crystalsSpent=spent,crystalLimit=budget,running=False,error=error,
  taskFailurePolicy='skip-task-and-continue',finishedScan=True,skippedTasks=list(dict.fromkeys([*(row['activity'] for row in failures),*quarantined_tasks])),
  **task_failures.reporting(failures,error),**totals.snapshot())
