import refill_policy,credit_policy
"""Sequential account routines with one shared crystal allowance and visible blocked steps."""
import gzip,json,copy
from pathlib import Path
from protocol import decode,first,text,account_snapshot
import smart_snapshot,smart_daily_unlocks,event_first_clears
SNAPSHOT_POLICY="start-end-v2"
import activities,events,free_rewards,conquest,farming,shop,guild,war
import legends
import upgrades,campaigns,arena,objectives,questcombat
import bounty_contract_preparation
import fleet,coliseum,era_arena
import objective_resources,scavenger,unlocks
import smart_shipments
import modquests,questmodlevels,questshipments,queststores,questdonations,questcollection,questskills,questgear,modfarm,modmanage,datacrons,lightspeed,questpacks,questera,questtraining,questpromotions
import territory,grand_arena
import territory_war_enrollment
import operation_progress as op
import operation_log,energy_refills
import job_control,smart_task_failures as task_failures
from rewards import RewardTotals
with gzip.open(Path(__file__).with_name('relic-targets.json.gz'),'rt',encoding='utf8') as f:RELICS=json.load(f)
STEPS=['free','quests','dailies','arena','campaigns','events','conquest','relics','farming','shop','raids','ships','galacticWar','coliseum','eraArena','tb','gac','mods','datacrons','manageMods']

import era_overcharge
import era_progression

def untouched_coliseum_preflight(report):
 """Only a blocked read before any entry, upgrade, refill or uncertain cost."""
 return (isinstance(report,dict) and (str(report.get('error') or '').startswith('Coliseum combat preflight:')
         or report.get('nativeEntryFallback') is True and report.get('availability')=='ineligible' and report.get('error') is None)
         and report.get('battles')==0 and report.get('crystalsSpent')==0
         and not any(report.get(k) for k in ('spent','upgraded','earnedScore','verificationPending',
                  'reconciliationNeeded','spendingUncertain','costUnconfirmed','accountUnavailable'))
         and bool(report.get('results')) and all(row.get('status')=='blocked' for row in report['results']))


def planned_stages(steps,auto,resources,goal,farm_node):
 """Upper bound: unnecessary shipment/farming steps can be skipped."""
 n=sum(s in steps for s in ('free','quests','dailies','coliseum','events','eraArena','arena','conquest','campaigns','shop','raids','tb','gac','mods','datacrons','manageMods'))
 n+=5*int('ships' in steps)+int('galacticWar' in steps and 'dailies' not in steps)
 if auto and (goal or 'quests' in steps):n+=1
 if auto and (goal or 'quests' in steps):n+=1+2*resources
 if auto and 'quests' in steps:n+=16
 if goal and not resources:n+=4
 if resources and (goal or 'quests' in steps):n+=3
 if resources and 'quests' in steps:n+=3
 n+=int('farming' in steps and bool(farm_node))+int('dailies' in steps)+int('free' in steps or 'quests' in steps)+2*int('quests' in steps)
 n+=int('campaigns' in steps and ('free' in steps or 'quests' in steps))
 n+=int('campaigns' in steps and ('quests' in steps or auto))
 n+=int(any(s in steps for s in ('coliseum','eraArena')))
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

def merrick_rows(initial,profile):
 return [q for q in objectives.overview(initial,profile['serverTime']) if (q.get('characterQuest') or {}).get('base')=='GENERALMERRICK']

def claim_merrick(session,profile):
 rows=merrick_rows(session._initial,profile)
 keys={'objective:'+q['id'] for q in rows}|{'headline:'+q['characterQuest']['blockId'] for q in rows}
 return free_rewards.claim_all_free(session,keys=keys,enrich_result=False)

def merrick_summary(initial,profile):
 rows=merrick_rows(initial,profile)
 return dict(total=len(rows),progressComplete=sum(bool(q.get('progressComplete') or q.get('claimed')) for q in rows),claimed=sum(bool(q.get('claimed')) for q in rows),remaining=[dict(id=q['id'],description=q['description'],current=q['current'],target=q['target'],claimBlocked=q.get('claimBlocked')) for q in rows if not q.get('claimed')])

@energy_refills.configured
@smart_snapshot.tracked(end_only=True)
@task_failures.scoped
@task_failures.planning
def run(session,payload,progress):
 if set(payload)-({'steps','galacticWarRoutine','coliseumRoutine','merrickRoutine','eventsRoutine','raidRoutine','shipmentRoutine','modOptions','crystalLimit','dailyCrystalSpendingOnly','shopLimits','farmNode','relicStock','conquestShare','conquestMaxBattles','conquestFeatId','conquestResume','legendGoal','autoUpgrades','upgradeCreditLimit','shipCreditLimit','dailyCreditLimit','autoResources','autoFarming','prioritizeQuests','repeatQuestCombat'}|energy_refills.KEYS):raise ValueError('Unknown Smart complete setting')
 events_routine=event_first_clears.routine_enabled(payload)
 coliseum_routine=payload.get('coliseumRoutine',True);merrick_routine=payload.get('merrickRoutine',True)
 if type(coliseum_routine)!=bool or type(merrick_routine)!=bool:raise ValueError('Invalid Coliseum or Merrick routine setting')
 gw_routine=payload.get('galacticWarRoutine',True)
 shipment_routine=payload.get('shipmentRoutine',True)
 if type(shipment_routine)!=bool:raise ValueError('Invalid automatic shipment setting')
 if type(gw_routine)!=bool:raise ValueError('Invalid Galactic War routine setting')
 mod_options=modmanage.options(payload.get('modOptions',{}))
 daily_crystals_only=payload.get('dailyCrystalSpendingOnly',False)
 if type(daily_crystals_only)!=bool:raise ValueError('Invalid daily-only crystal spending setting')
 goal=payload.get('legendGoal','')
 if goal and goal not in {g['id'] for g in legends.GOALS}:raise ValueError('Choose a supported Galactic Legend')
 resources=payload.get('autoResources',payload.get('autoFarming',False))
 if type(resources)!=bool:raise ValueError('Invalid automatic resource setting')
 auto_farming=payload.get('autoFarming',False)
 if type(auto_farming)!=bool:raise ValueError('Invalid automatic farming setting')
 prioritize_quests=payload.get('prioritizeQuests',False)
 if type(prioritize_quests)!=bool:raise ValueError('Invalid quest priority setting')
 repeat_combat=payload.get('repeatQuestCombat',True)
 if type(repeat_combat)!=bool:raise ValueError('Invalid quest repeat setting')
 auto=payload.get('autoUpgrades',False)
 if type(auto)!=bool:raise ValueError('Select a valid upgrade option')
 upgrade_limit=credit_policy.validate(payload.get('upgradeCreditLimit',credit_policy.FULL if auto or resources or merrick_routine else 0),1)
 daily_limit=credit_policy.validate(payload.get('dailyCreditLimit',credit_policy.FULL),1)
 steps=payload.get('steps',STEPS);budget=payload.get('crystalLimit',0);stock=payload.get('relicStock',100);share=payload.get('conquestShare',50)
 raid_routine=payload.get('raidRoutine','raids' in steps)
 if type(raid_routine) is not bool:raise ValueError('Choose a valid automatic raid setting')
 conquest_maximum=payload.get('conquestMaxBattles',500)
 conquest_focus=payload.get('conquestFeatId');conquest_resume=payload.get('conquestResume',True)
 if conquest_focus is not None and not isinstance(conquest_focus,str) or type(conquest_resume) is not bool:raise ValueError('Choose valid Conquest continuation settings')
 if type(conquest_maximum) is not int or not 1<=conquest_maximum<=500:raise ValueError('Choose 1–500 Conquest battles per Smart run')
 if not isinstance(steps,list) or any(s not in STEPS for s in steps) or len(set(steps))!=len(steps):raise ValueError('Choose supported Smart complete activities')
 # Standard Smart always covers GW, including older callers with saved exclusions.
 steps=list(dict.fromkeys([*steps,*(['galacticWar'] if gw_routine else []),*(['coliseum'] if coliseum_routine else []),*(['events'] if events_routine else []),*(['raids'] if raid_routine else [])]))
 focused_conquest_only=conquest_focus is not None and set(steps)<={'free','conquest'}
 coliseum_auto=auto or coliseum_routine
 if energy_refills.enabled() and 'quests' in steps:prioritize_quests=True
 if type(budget)!=int or not 0<=budget<=100000 or type(stock)!=int or not 0<=stock<=10000 or type(share)!=int or not 0<=share<=100:raise ValueError('Invalid crystal limit, Conquest share or relic stock target')
 limits=credit_policy.shop_limits(payload.get('shopLimits',{}),shop.CURRENCIES.values(),defaults='shopLimits' not in payload)
 if gw_routine or 'shopLimits' not in payload:limits['14']=credit_policy.FULL
 ship_limit=credit_policy.validate(payload.get('shipCreditLimit',credit_policy.FULL),19)
 profile=account_snapshot(session)
 if conquest_focus is not None and len([f for f in conquest.overview(session._initial).get('feats',[]) if f['id']==conquest_focus])!=1:raise ValueError('Choose one currently saved Conquest feat')
 local_snapshot=getattr(session,'_smart_snapshot',None)
 if local_snapshot is not None:
  if not hasattr(local_snapshot,'practice_steps'):
   local_snapshot.practice_steps=tuple(s for s in ('ships','galacticWar') if s in steps or s=='galacticWar' and 'dailies' in steps)
  local_snapshot.mod_cleanup_requested=getattr(local_snapshot,'mod_cleanup_requested',False) or 'manageMods' in steps
  local_snapshot.daily_completion_requested=getattr(local_snapshot,'daily_completion_requested',False) or 'dailies' in steps
  local_snapshot.quest_completion_requested=getattr(local_snapshot,'quest_completion_requested',False) or 'quests' in steps
 if local_snapshot is not None:local_snapshot.event_clear_selected=getattr(local_snapshot,'event_clear_selected',False) or 'events' in steps
 if local_snapshot is not None and not hasattr(local_snapshot,'coliseum_selected'):local_snapshot.coliseum_selected='coliseum' in steps
 spent=0;results=[];details={};totals=RewardTotals();error=None;failures=[];attention_errors=[];quarantined_tasks=[]
 failure_run=session._smart_task_failure_run;failure_owner=object()
 nested_quest_pass=bool(failure_run.frames)
 if local_snapshot is not None and not nested_quest_pass:local_snapshot.episode_rewards_requested=True
 if not nested_quest_pass:failure_run.smart_steps=frozenset(steps)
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
 def upgrade_spent():
  return sum(task_failures.amount(r.get('creditsSpent')) for r in details.values() if isinstance(r,dict))
 def upgrade_allowance(extra=0):
  return credit_policy.remaining(upgrade_limit,profile,1,upgrade_spent()+extra)
 def upgrade_budget(reserve=0):
  if upgrade_limit==credit_policy.FULL and not reserve:return credit_policy.FULL
  return max(0,upgrade_allowance()-reserve)
 def ship_spent():
  return sum(max(task_failures.amount(r.get('shipCreditsSpent')),task_failures.amount(r.get('shipMaterialsSpent'))) for r in details.values() if isinstance(r,dict))
 def ship_allowance():
  return credit_policy.remaining(ship_limit,profile,19,ship_spent())
 def ship_budget():
  return credit_policy.FULL if ship_limit==credit_policy.FULL else ship_allowance()
 def store_budgets(include_gw=False):
  budgets=credit_policy.shop_remaining(limits,details,energy_refills.shopping_allowance(allowance()))
  if not include_gw:budgets['14']=0
  return budgets
 def quest_shipments():
  available=credit_policy.remaining(store_budgets().get('1',0),profile,1)
  return questshipments.run(session,dict(creditLimit=max(0,min(available,upgrade_allowance())-modquests.credit_reserve(session._initial,profile))),observe)
 def guild_purchases():
  cap=store_budgets().get('17',0)
  return queststores.run(session,dict(tokenLimit=cap) if 'shopLimits' in payload else {},observe)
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
  # This callback owns the Session and has completed its native stage. Manual
  # guild reads may use this planning point; no purchases/admin RPCs are run.
  import live_controls
  live_controls.planning_boundary(session,profile)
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
   problem=result.get('error');items=result.get('results') or []
   blocked=bool(items) and all(row.get('status') in ('blocked','skipped','official battle required','handled by Grand Arena') for row in items)
   waiting=bool(items) and all(row.get('status')=='waiting' for row in items)
   status='needs attention' if problem or uncertain or result.get('completedWithErrors') else 'blocked' if blocked else 'waiting' if waiting else 'incomplete' if result.get('complete') is False else 'finished'
   reason=problem or ('Some tasks failed. See the task warnings.' if nested else None)
   if not reason and label=='Eligible events' and result.get('eventSummary'):
    info=result['eventSummary']
    reason=f"{info['simulated']} verified SIMs, {info['needsClear']} need a clear, {info['capped']} at the daily cap, {info['locked']} locked."
    if not info['simulated'] and status=='finished':status='incomplete' if info['attempted'] else 'waiting'
   if not reason and (blocked or waiting):reason=next((row.get('reason') for row in items if row.get('reason')),None)
   results.append(dict(activity=label,status=status,reason=reason))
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
 def daily_calls(*,after_progress=False):
  nonlocal profile
  rows=[];daily_spent=0;daily_credits=0;daily_error=None;daily_totals=RewardTotals();daily_sims=0;daily_attention=[]
  def remaining_allowance():return min(max(0,budget-spent-daily_spent),farming.balance(profile,2))
  def remaining_credits():return upgrade_allowance(daily_credits)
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
    meaning='RECORDNOTFOUND' if rejected['serverCode']==32 else f"server code {rejected['serverCode']}"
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
      meaning='RECORDNOTFOUND' if blocked['serverCode']==32 else f"server code {blocked['serverCode']}"
      daily_error=f"No eligible alternative daily training candidate remains after {blocked['name']} training to level {blocked['target']} ({meaning}). Stopped without retrying."
      reason=daily_error
     rows.append(dict(activity=label,status='blocked',reason=reason));break
    *_,req,quote=min(choices,key=lambda row:row[:2]);before_daily=activities.remaining(profile,fragment)
    callback=lambda:upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=remaining_credits()),observe,requirements=[req],max_actions=1,enrich_result=False,batch_actions=False)
    if kind=='level':
     with training_scope(session,quote,daily['id']) as attempt:outcome=run_daily(label,callback,upgrade=True,training_attempt=attempt)
     if outcome.get('blockedTrainingCandidate'):
      if len(rejected_bases(session))>=3:
       daily_error='Three distinct daily training candidates were rejected. Stopped without retrying.';break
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
  # A standalone Complete Quests pass shares its credit cap across upgrade
  # and shipment costs. Top-level Smart uses separate per-account caps.
  shipment_cap=credit_policy.after_spending(daily_limit,sum(row.get('dailyShipmentCreditsSpent',0) for row in details.values()))
  if nested_quest_pass:
   shipment_cap=min(remaining_credits(),credit_policy.remaining(daily_limit,profile,1))
  shipment_result=run_daily('shipments and remaining energy',lambda:activities.run_resource_dailies(session) if shipment_cap==credit_policy.FULL else activities.run_resource_dailies(session,credit_limit=shipment_cap))
  shipment_spent=sum(task_failures.amount(row.get('credits')) for row in shipment_result.get('results',[]) if row.get('activity')=='Shipments')
  run_daily('challenge battles',lambda:activities.run_challenge_dailies(session))
  # Era Arena also satisfies the either-Era-or-Fleet daily. Use only the
  # outstanding daily attempts here; the selected optional Arena stage may
  # use other free attempts after all dailies have had their first turn.
  era_needed=max([0]+[d['target']-d['current'] for d in profile.get('dailies',[]) if not d.get('claimed') and d['target']>d['current'] and 'era arena' in d.get('description','').lower()])
  if not daily_error and era_needed:run_daily('Era Arena daily',lambda:era_arena.daily(session,observe,crystal_limit=remaining_allowance()))
  def coliseum_daily(session):
   if coliseum_routine:
    if activities.remaining(profile,'coliseum_battle')<=0:return profile,dict(results=[],battles=0,crystalsSpent=0,error=None)
    return coliseum.run(session,dict(maxBattles=1,autoUpgrades=coliseum_auto),observe)
   if 'coliseum' in steps:
    fresh,report=coliseum.daily(session,auto_upgrades=auto,progress=observe,crystal_limit=remaining_allowance())
    # A zero-cost metadata preflight is an eligibility block. The selected
    # Coliseum stage and final daily proof still determine the outcome.
    if untouched_coliseum_preflight(report):
     report=dict(report,preflightBlocked=report['error'],error=None)
    return fresh,report
   return activities.run_coliseum_daily(session)
  def galactic_war(session):
   if 'galacticWar' in steps:return war.automatic(session,observe,include_daily=True)
   return activities.run_galactic_war_daily(session)
  for label,callback in (('Fleet Arena daily',activities.run_arena_daily),('Coliseum daily',coliseum_daily),('Galactic War daily',galactic_war)):
   run_daily(label,lambda callback=callback:callback(session))
  if not daily_error:run_daily('claim completed dailies',lambda:free_rewards.claim_all_free(session))
  return profile,dict(results=rows,crystalsSpent=daily_spent,creditsSpent=daily_credits,dailyShipmentCreditsSpent=shipment_spent,sims=daily_sims,error='; '.join(daily_attention) or daily_error,
                      blockedTrainingCandidates=[row['rejectedAction'] for row in rows if row.get('rejectedAction')],**daily_totals.snapshot())
 # Opt-in can close while long daily/quest work is running. This free signup
 # uses native event/map status and its exact phase deadline, then dailies keep
 # their priority over all other optional account mutations.
 if guild_signup:stage('Territory War signup',lambda:territory_war_enrollment.run(session,{},observe),key='territory-war-signup')
 if not error and 'tb' in steps:stage('Territory Battles deployment',lambda:territory.auto_deploy_tb(session,{},observe))
 if (not error and not focused_conquest_only and any(s in steps for s in ('free','quests','dailies','coliseum','eraArena'))
     and era_overcharge.has_work(session._initial,profile,auto or coliseum_routine)):
  stage('Era rewards before battles',lambda:era_overcharge.run(session,dict(apply=auto or coliseum_routine),observe),key='era-overcharge')
 if not error and 'raids' in steps:
  import guild_raid_battles
  stage('Free raid attempts and saved scores',lambda:guild_raid_battles.run(session,dict(maxAttempts=5),observe))
  stage('Earned raid rewards',lambda:guild.claim_rewards(session,{},observe))
 daily_checked_level=profile.get('level',85)
 if not error and 'dailies' in steps:stage('Daily objectives first',daily_calls,key='daily-first')
 elif not error and 'galacticWar' in steps:stage('Galactic War',lambda:war.automatic(session,observe,include_daily=True),key='galactic-war')
 if not error and (gw_routine or 'shop' in steps) and credit_policy.remaining(limits.get('14',0),profile,14)>0:
  stage('Needed Galactic War shards and blueprints',lambda:shop.buy(session,dict(limits={'14':store_budgets(include_gw=True).get('14',0)}),observe,needs=objective_resources.galactic_war_needs(session._initial,profile)))
 if not error and shipment_routine and not nested_quest_pass:
  stage('Needed shipment shards and Era materials',lambda:smart_shipments.run(session,{},observe))
 if not error and auto and 'conquest' in steps:
  import conquest_blind
  if conquest_blind.has_work(session._initial):
   def prepare_conquest_feats():
    availability=conquest.smart_availability(session,profile)
    if availability['available']:
     q=conquest.overview(session._initial)
     if conquest_focus is not None:q=dict(q,feats=[f for f in q['feats'] if f['id']==conquest_focus])
     return conquest_blind.prepare(session,profile,upgrade_budget(),observe,quote=q,fund_credits=True)
    return profile,dict(results=[dict(activity='Conquest feat preparation',status='skipped',reason=availability['reason'])],creditsSpent=0,error=None)
   stage('Conquest feat ability preparation',prepare_conquest_feats)
 if not error and auto and 'quests' in steps:
  stage('Unlock owned-shard character quest actors',lambda:unlocks.unlock_available(session,observe,bases=objective_resources.combat_unlock_targets(session._initial,profile),credit_limit=upgrade_budget(),ship_limit=ship_budget()))
 if not error and 'gac' in steps:stage('Grand Arena setup and attack quests',lambda:grand_arena.automatic(session,{},observe))
 if not error and any(s in steps for s in ('coliseum','eraArena')):
  calendar_keys=free_rewards.loaned_era_calendar_keys(session._initial,profile['serverTime'])
  if calendar_keys:
   stage('Loaned Era calendar rewards',lambda:free_rewards.claim_all_free(session,keys=calendar_keys),key='loaned-era-calendar')
 if not error and auto and any(s in steps for s in ('coliseum','eraArena')) and era_progression.has_work(session._initial,profile):
  stage('Owned Era upgrades',lambda:era_progression.run(session,{},observe),key='owned-era-upgrades')
 if not error and merrick_routine and merrick_rows(session._initial,profile):
  stage('Merrick ready quest characters',lambda:unlocks.unlock_available(session,observe,bases=objective_resources.combat_unlock_targets(session._initial,profile,'GENERALMERRICK'),credit_limit=upgrade_budget(),ship_limit=ship_budget()))
  if not error:stage('Merrick owned Era upgrades',lambda:questera.run(session,dict(characterBase='GENERALMERRICK'),observe))
 if (not error and not focused_conquest_only and any(s in steps for s in ('free','quests','dailies','coliseum','eraArena'))
     and era_overcharge.has_work(session._initial,profile,auto or coliseum_routine)):
  stage('Era rewards and Overcharge stats',lambda:era_overcharge.run(session,dict(apply=auto or coliseum_routine),observe),key='era-overcharge')
 if not error and 'coliseum' in steps:
  def run_coliseum_with_fallback():
   pending=getattr(session,'_coliseum_pending',[])
   if pending and all(item.get('report',{}).get('verificationPending') and not item['report'].get('error') for item in pending):
    return profile,dict(results=[dict(activity='Coliseum score combat',status='waiting',
        reason='Daily participation was accepted; waiting for the final saved-account check')],battles=0,crystalsSpent=0,error=None)
   value=coliseum.run(session,dict(maxBattles=15,autoUpgrades=coliseum_auto),observe)
   profile_now,report=value[:2]
   # Proper combat is preferred, but a metadata/segment qualification drift
   # occurs before BattleStart and therefore cannot have consumed an attempt.
   # Fall back to the proven native score-entry path instead of turning the
   # entire Smart run into a blocked account.
   if untouched_coliseum_preflight(report):
    profile_now, fallback=coliseum.run(session,dict(maxBattles=1,properCombat=False),observe)
    fallback=dict(fallback);fallback['properCombatFallback']=True
    fallback.setdefault('results',[]).insert(0,dict(activity='Coliseum proper combat',status='fallback',
     reason=('Shared loaned Era level is zero; used the native client-reported participation route without inventing unit levels'
       if report.get('nativeEntryFallback') and report.get('nativeEntryFallbackReason')!='boss-unavailable'
       else 'Local combat support is unavailable for the current boss or metadata; used the native client-reported participation route without consuming a prior attempt')))
    return profile_now,fallback
   return value
  stage('Coliseum free battles and Era upgrades',run_coliseum_with_fallback)
 if not error and merrick_routine and merrick_rows(session._initial,profile):
  stage('Merrick supported quest battles',lambda:questcombat.run(session,dict(characterBase='GENERALMERRICK',maxBattles=100,crystalLimit=allowance()),observe))
  if not error:stage('Merrick earned quest rewards',lambda:claim_merrick(session,profile))
 # Per-account ceilings cover the whole Smart run, including newly received mods.
 mod_state=None;mod_done=False
 def manage_mods():
  nonlocal mod_state,mod_done
  configured=dict(equipBest=True,maxUnits=500,maxClaims=500) | mod_options
  previous=details.get('Stored and mailbox mods',{})
  for key,field,default in (('maxUnits','equipActions',500),('maxClaims','mailClaimed',500),('maxSold','sold',500),('maxReveals','revealSteps',100)):
   configured[key]=max(0,configured.get(key,default)-previous.get(field,0))
  remaining=max(0,configured.get('revealCreditLimit',0)-previous.get('creditsSpent',0))
  reserve=modquests.credit_reserve(session._initial,profile) if auto and remaining and upgrade_allowance()>0 else 0
  configured['revealCreditLimit']=min(remaining,max(0,upgrade_allowance()-reserve)) if auto else 0
  updated,outcome=modmanage.run(session,configured,observe)
  mod_done=not outcome.get('error')
  if mod_done:mod_state=modmanage.state_key(session._initial)
  return updated,outcome
 if not error and 'manageMods' in steps:stage('Stored and mailbox mods',manage_mods)
 if not error and 'free' in steps and 'dailies' not in steps:stage('Free rewards and inbox',lambda:free_rewards.claim_all_free(session),key='free-rewards')
 if not error and auto and (goal or 'quests' in steps):
  # A nested quest pass must not spend another token or retry a failed use.
  failure_run.lightspeed_checked=True
  stage('Owned Lightspeed tokens',lambda:lightspeed.run(session,dict(legendGoal=goal),observe))
 if not error and auto and 'quests' in steps:stage('Owned-material Era level quests',lambda:questera.run(session,{},observe))
 if not error and auto and 'quests' in steps:stage('Owned-material training lessons',lambda:questtraining.run(session,dict(creditLimit=upgrade_allowance()),observe))
 if not error and auto and 'quests' in steps:stage('Owned-shard promotion lessons',lambda:questpromotions.run(session,{},observe))
 if not error and auto and 'quests' in steps and bounty_contract_preparation.pending(session._initial,profile):
  stage('Bounty Hunter contract leader preparation',lambda:bounty_contract_preparation.run(session,dict(creditLimit=upgrade_allowance()),observe))
 if not error and auto and not goal and 'quests' in steps and questgear.ready_investment(session._initial,profile,upgrade_allowance()):
  stage('Owned-material gear investments',lambda:questgear.run_investments(session,dict(creditLimit=upgrade_allowance()),observe))
 # Activate eligible ships before checking fleet readiness. Requote after
 # quest rewards and the selected store purchases in the later Fleet pass.
 if not error and 'ships' in steps and fleet.ready(session._initial,profile):
  stage('Activate ships from owned blueprints',lambda:fleet.run(session,dict(shipCreditLimit=ship_budget()),observe,activations_only=True),key='fleet-upgrades')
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
   credit_cap=upgrade_budget(modquests.credit_reserve(session._initial,profile) if resources and 'quests' in steps else 0)
   stage('Apply available objective upgrades',lambda:upgrades.run(session,dict(legendGoal=goal or 'QUESTS',creditLimit=credit_cap),observe))
   if not error and 'quests' in steps:
    stage('Quest progress after upgrades',lambda:complete_quests(session,dict(crystalLimit=allowance(),creditLimit=0,autoUpgrades=False,autoResources=False,prioritizeQuests=True,repeatCombat=repeat_combat,legendGoal=goal,maxPasses=3),observe),key='quest-completion')
 if not error and resources and 'quests' in steps:
  stage('Data-card quests',lambda:questpacks.run(session,dict(maxCards=100 if repeat_combat else 1),observe))
 if not error and resources and 'quests' in steps:
  stage('Shipment purchase quests',quest_shipments)
 if not error and resources and 'quests' in steps and queststores.plans(session._initial,profile):
  stage('Guild Store spending quests',guild_purchases)
 if not error and auto and (goal or 'quests' in steps) and (not prioritize_quests or energy_refills.current() is not None):
  if resources:
   needed=objective_resources.needs(session._initial,profile,goal,include_quests='quests' in steps)
   stage('Objective scavenger materials',lambda:scavenger.run(session,needed,observe,credit_limit=upgrade_allowance()))
   if not error and needed:stage('Required objective shipments',lambda:shop.buy(session,dict(limits=store_budgets()),observe,needs=objective_resources.needs(session._initial,profile,goal,include_scrap_inputs=True,include_quests='quests' in steps)))
  if not error and not goal and 'quests' in steps and questgear.ready_investment(session._initial,profile,upgrade_allowance()):
   stage('Gear investments after resource preparation',lambda:questgear.run_investments(session,dict(creditLimit=upgrade_allowance()),observe))
  if auto and not error:stage('Legend prerequisite upgrades',lambda:upgrades.run(session,dict(legendGoal=goal or 'QUESTS',creditLimit=upgrade_budget(modquests.credit_reserve(session._initial,profile) if 'quests' in steps else 0)),observe))
 if not error and auto and 'quests' in steps:stage('Ship quest upgrades',lambda:fleet.quest_upgrades(session,dict(shipCreditLimit=ship_budget()),observe))
 if not error and auto and 'quests' in steps:
  stage('Ability-rank quest upgrades',lambda:questskills.run(session,dict(creditLimit=max(0,upgrade_allowance()-modquests.credit_reserve(session._initial,profile))),observe))
 if not error and auto and 'quests' in steps:
  stage('Gear action quests',lambda:questgear.run(session,dict(creditLimit=max(0,upgrade_allowance()-modquests.credit_reserve(session._initial,profile))),observe))
 if not error and auto and 'quests' in steps:
  stage('Owned-shard collection quests',lambda:questcollection.run(session,dict(creditLimit=max(0,upgrade_allowance()-modquests.credit_reserve(session._initial,profile)),shipCreditLimit=ship_allowance()),observe))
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
 if not error and 'ships' in steps:
  stage('Ship blueprints and upgrades',lambda:fleet.run(session,dict(shipCreditLimit=ship_budget(),shopLimits=store_budgets()),observe),key='fleet-upgrades')
 # The Ships step must bootstrap SIM eligibility even when the separate
 # Campaigns step is off. Use stored Fleet energy, with no extra refills.
 fleet_battles=sum(details.get(label,{}).get('battlesStarted',0) for label in ('Campaign three-star clears','Campaign clears after quest and roster progress'))
 if not error and 'ships' in steps and fleet_battles<1000 and fleet.pending_clears(session._initial):
  stage('Fleet three-star clears',lambda:fleet.clear_missions(session,dict(crystalLimit=0,maxBattles=1000-fleet_battles),observe),key='fleet-clears')
 event_checked_state=None
 if not error and 'events' in steps and event_first_clears.pending(session):
  stage('Newly eligible free event first clears',lambda:event_first_clears.run(session,observe),key='event-first-clears')
 if not error and 'events' in steps:stage('Eligible events',lambda:events.run_events(session,authentic_only=True))
 if 'events' in steps:event_checked_state=event_first_clears._roster_signature(session._initial)
 if not error and 'eraArena' in steps:stage('Era Arena free attempts',lambda:era_arena.optional(session,profile,observe))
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
  if not error:stage('Objective scavenger after farming',lambda:scavenger.run(session,objective_resources.needs(session._initial,profile,goal,include_quests='quests' in steps),observe,credit_limit=upgrade_allowance()))
  if not error and auto and not goal and 'quests' in steps and questgear.ready_investment(session._initial,profile,upgrade_allowance()):
   stage('Gear investments after farming',lambda:questgear.run_investments(session,dict(creditLimit=upgrade_allowance()),observe))
  if not error and auto:stage('Apply acquired objective upgrades',lambda:upgrades.run(session,dict(legendGoal=goal or 'QUESTS',creditLimit=upgrade_budget(modquests.credit_reserve(session._initial,profile) if 'quests' in steps else 0)),observe))
 if not error and auto and 'quests' in steps:stage('Mod enhancement quests',lambda:questmodlevels.run(session,dict(creditLimit=max(0,upgrade_allowance()-modquests.credit_reserve(session._initial,profile))),observe,enrich_result=False))
 if not error and auto and 'quests' in steps:stage('Mod slicing quest upgrades',lambda:modquests.run(session,dict(creditLimit=upgrade_allowance()),observe))
 if not error and 'conquest' in steps:
  conquest_budget=min(allowance(),budget*share//100)
  def conquest_calls():
   availability=conquest.smart_availability(session,profile)
   if availability['available']:return conquest.execute(session,dict(crystalLimit=conquest_budget,maxBattles=conquest_maximum,autoPrepareFeats=auto,autoFundCredits=auto,prepareCreditLimit=upgrade_budget() if auto else 0,**({'featId':conquest_focus} if conquest_focus is not None else {})),observe,'run')
   return profile,dict(results=[dict(activity='Conquest',status='skipped',reason=availability['reason'])])
  stage('Conquest',conquest_calls)
 if not error and auto_farming and 'farming' in steps and payload.get('farmNode') and (not (prioritize_quests and 'quests' in steps) or energy_refills.current() is not None):
  stage('Selected farming target',lambda:farming.run(session,dict(nodeId=payload['farmNode'],crystalLimit=allowance(),maxSims=1000),observe))
 elif not error and 'farming' in steps and prioritize_quests and 'quests' in steps and energy_refills.current() is None:results.append(dict(activity='Selected farming target',status='skipped',reason='Quest priority is enabled; farming is disabled for this run'))
 elif not error and 'farming' in steps:results.append(dict(activity='Selected farming target',status='skipped' if not auto_farming else 'not configured',reason='Energy farming is disabled for this run' if not auto_farming else 'Choose a cleared node under Farming'))
 # Explicit farms and prerequisites keep priority. The Fleet step spends
 # only remaining fleet energy, even with general material farming disabled.
 if not error and 'ships' in steps and not details.get('Fleet three-star clears',{}).get('error'):
  stage('Fleet energy and blueprints',lambda:fleet.spend_energy(session,observe),key='fleet-energy')
  if not error and not failure_run.quarantined and not details.get('Fleet energy and blueprints',{}).get('error') and fleet.ready(session._initial,profile):
   stage('Activate ships after farming',lambda:fleet.run(session,dict(shipCreditLimit=ship_budget()),observe,activations_only=True),key='fleet-upgrades')
 if not error and 'dailies' in steps and profile.get('level',85)>daily_checked_level:
  def unlocked_dailies():
   nonlocal profile
   profile=smart_daily_unlocks.refresh(session,daily_checked_level)
   return daily_calls(after_progress=True)
  stage('Dailies unlocked by level progress',unlocked_dailies,key='daily-unlocks')
 if not error and 'dailies' in steps:stage('Final daily reward pickup',lambda:free_rewards.claim_all_free(session),key='free-rewards')
 if not error and 'shop' in steps and not (prioritize_quests and 'quests' in steps):
  stage('Shop purchases',lambda:shop.buy(session,dict(limits=store_budgets()),observe,needs=objective_resources.needs(session._initial,profile,goal,include_scrap_inputs=True,include_quests='quests' in steps)) if resources else shop.buy(session,dict(limits=store_budgets()),observe))
 elif not error and 'shop' in steps and prioritize_quests and 'quests' in steps:results.append(dict(activity='Shop purchases',status='skipped',reason='Quest priority is enabled; optional purchases are disabled for this run'))
 if not error and 'mods' in steps:stage('Five-dot mod farming',lambda:modfarm.run(session,dict(crystalLimit=allowance(),maxSims=120),observe))
 if not error and 'datacrons' in steps:stage('Owned-resource Datacron upgrades',lambda:datacrons.run(session,{},observe))
 # Free rewards were already attempted at the start. Repeat that endpoint
 # only for a quest run, where battles may have made new quest rewards ready.
 if not error and 'quests' in steps:stage('Final reward pickup',lambda:free_rewards.claim_all_free(session),key='free-rewards')
 if not error and 'quests' in steps and not quests_completed_first:
  from questcomplete import run as complete_quests
  stage('Quests and achievements',lambda:complete_quests(session,dict(crystalLimit=allowance(),creditLimit=0 if prioritize_quests else upgrade_budget(),shipCreditLimit=ship_budget(),shopLimits=store_budgets(),dailyCreditLimit=credit_policy.after_spending(daily_limit,details.get('Daily objectives first',{}).get('dailyShipmentCreditsSpent',0)),autoUpgrades=auto,autoResources=resources and not prioritize_quests,autoFarming=auto_farming and not prioritize_quests,prioritizeQuests=prioritize_quests,repeatCombat=repeat_combat,legendGoal=goal,maxPasses=3),observe),key='quest-completion')
 if not error and mod_done and not failure_run.quarantined and mod_state!=modmanage.state_key(session._initial):
  stage('New mods and newly eligible slots',manage_mods)
 if (not error and any(s in steps for s in ('quests','coliseum','eraArena'))
     and era_overcharge.has_work(session._initial,profile,auto or coliseum_routine)):
  stage('New Era rewards and Overcharge stats',lambda:era_overcharge.run(session,dict(apply=auto or coliseum_routine),observe),key='era-overcharge')
 # Later quests, activations and upgrades can unlock tiers after the event
 # stage. Reconcile that roster frontier before the final account proof.
 if (not error and not failure_run.quarantined and 'events' in steps
     and event_checked_state!=event_first_clears._roster_signature(session._initial) and event_first_clears.pending(session)):
  stage('Solo event tiers unlocked later in this run',lambda:event_first_clears.run(session,observe),key='event-first-clears')
  if not error and details.get('Solo event tiers unlocked later in this run',{}).get('battlesStarted',0):
   stage('Rewards after solo event clears',lambda:free_rewards.claim_all_free(session),key='free-rewards')
 pending=[d['description'] for d in profile.get('dailies',[]) if not d.get('claimed')]
 if 'dailies' in steps and pending:results.append(dict(activity='Remaining dailies',status='incomplete',reason='; '.join(pending)))
 error='; '.join(dict.fromkeys(attention_errors)) or error
 return profile,dict(results=results,details=details,crystalsSpent=spent,crystalLimit=budget,creditsSpent=upgrade_spent(),shipCreditsSpent=ship_spent(),dailyShipmentCreditsSpent=details.get('Daily objectives first',{}).get('dailyShipmentCreditsSpent',0),running=False,error=error,
  conquestAutomation=dict(selected='conquest' in steps,enabled=conquest_resume,autoPrepare=auto,featId=conquest_focus,creditLimit=credit_policy.after_spending(upgrade_limit,upgrade_spent())),raidRoutine=raid_routine,galacticWarRoutine=gw_routine,coliseumRoutine=coliseum_routine,merrickRoutine=merrick_routine,eventsRoutine=events_routine,merrick=merrick_summary(session._initial,profile) if merrick_routine else None,taskFailurePolicy='skip-task-and-continue',finishedScan=True,skippedTasks=list(dict.fromkeys([*(row['activity'] for row in failures),*quarantined_tasks])),
  **task_failures.reporting(failures,error),**totals.snapshot())
