import refill_policy
"""Bounded repeated quest passes, fresh progress checks and shared spending limits."""
import hashlib,copy,energy_refills
from protocol import field,decode,first,account_snapshot,finish_snapshot
import traincraft
import objectives,upgrades,unlocks,smart,questcombat,events
import objective_resources,scavenger,shop
import modquests,questmodlevels,fleet,questmissions,questlevels,questshipments,queststores,questdonations,questcollection,questskills,questgear,lightspeed,questpacks,questera,questtraining,questpromotions
import verified_quest_battles
import bounty_contract_preparation
from farming import balance
import credit_policy
from operation_log import emit
import operation_progress as op
import job_control,smart_task_failures as task_failures
from rewards import RewardTotals

def signature(initial,profile):
 quests=tuple((q['id'],q['current'],q['claimed'],tuple((t.get('id'),t.get('current'),t.get('claimed')) for t in q.get('tasks',[]))) for q in objectives.overview(initial,profile['serverTime'],include_daily=True) if not q.get('passGated'))
 inventory=hashlib.sha256(b''.join(initial.get(5,[]))).digest()
 return quests,inventory

def combat_signature(session,profile):
 # Native raw values are immutable bytes/integers; copy their containers so
 # an in-place list replacement cannot make an earlier signature change too.
 # Include the planner's public roster/clock and learned encounter evidence.
 return (tuple((tag,tuple(values)) for tag,values in sorted(session._initial.items())),
         profile.get('allyCode'),profile.get('level'),profile.get('serverTime'),getattr(session,'server_time',None),
         copy.deepcopy(profile.get('roster',[])),copy.deepcopy(getattr(session,'_campaign_enemy_catalogue',{})))
@energy_refills.configured
@task_failures.scoped
def run(session,payload,progress):
 if set(payload)-({'crystalLimit','creditLimit','shipCreditLimit','dailyCreditLimit','shopLimits','autoUpgrades','legendGoal','maxPasses','autoResources','autoFarming','prioritizeQuests','repeatCombat'}|energy_refills.KEYS):raise ValueError('Unknown quest completion option')
 crystals=payload.get('crystalLimit',0);resources=payload.get('autoResources',True);auto=payload.get('autoUpgrades',resources);auto_farming=payload.get('autoFarming',False);passes=payload.get('maxPasses',3)
 if type(resources)!=bool:raise ValueError('Invalid automatic resource option')
 if type(auto_farming)!=bool:raise ValueError('Invalid automatic farming option')
 prioritize_quests=payload.get('prioritizeQuests',False)
 if type(prioritize_quests)!=bool:raise ValueError('Invalid quest priority option')
 repeat_combat=payload.get('repeatCombat',True)
 if type(repeat_combat)!=bool:raise ValueError('Invalid quest repeat option')
 if prioritize_quests:
  # Older callers used this switch to disable all preparation. Explicit
  # independent selections may still run after the ready quest battles.
  resources=payload.get('autoResources',False);auto=payload.get('autoUpgrades',False);auto_farming=payload.get('autoFarming',False)
 if type(crystals)!=int or not 0<=crystals<=100000 or type(auto)!=bool or type(passes)!=int or not 1<=passes<=5:raise ValueError('Set valid quest spending limits and pass count')
 goal=payload.get('legendGoal','')
 if goal and goal not in {g['id'] for g in smart.legends.GOALS}:raise ValueError('Choose a supported objective')
 credits=credit_policy.validate(payload.get('creditLimit',credit_policy.FULL if resources else 0),1)
 ships=credit_policy.validate(payload.get('shipCreditLimit',credit_policy.FULL),19)
 daily_limit=credit_policy.validate(payload.get('dailyCreditLimit',credit_policy.FULL),1)
 limits=credit_policy.shop_limits(payload.get('shopLimits',{}),shop.CURRENCIES.values(),defaults='shopLimits' not in payload)
 profile=account_snapshot(session)
 spent=0;credit_spent=0;ship_spent=0;daily_spent=0;results=[];details={};error=None;reason=None;failures=[];totals=RewardTotals()
 def allowance():return credit_policy.remaining(credits,profile,1,credit_spent)
 def ship_allowance():return credit_policy.remaining(ships,profile,19,ship_spent)
 def daily_allowance():return min(allowance(),credit_policy.remaining(daily_limit,profile,1,daily_spent))
 def exceeded():
  return spent>crystals or credit_policy.exceeded(credits,credit_spent) or credit_policy.exceeded(ships,ship_spent) or credit_policy.exceeded(daily_limit,daily_spent)
 def store_budgets():
  budgets=credit_policy.shop_remaining(limits,details,energy_refills.shopping_allowance(max(0,crystals-spent)))
  for currency,cap in ((1,allowance()),(19,ship_allowance())):
   key=str(currency)
   budgets[key]=min(cap,credit_policy.remaining(budgets.get(key,0),profile,currency))
  return budgets
 def account_costs(result,before_credits,before_ships):
  nonlocal credit_spent,ship_spent,daily_spent
  daily=task_failures.amount(result.get('dailyShipmentCreditsSpent'))
  daily_spent+=daily
  credit_spent+=max(0,before_credits-balance(profile,1),task_failures.amount(result.get('creditsSpent'))+daily,credit_policy.currency_spent(result,1))
  ship_spent+=max(0,before_ships-balance(profile,19),task_failures.amount(result.get('shipCreditsSpent')),task_failures.amount(result.get('shipMaterialsSpent')),credit_policy.currency_spent(result,19))
 failure_run=session._smart_task_failure_run;failure_owner=object()
 def report(value):
  progress(dict(value,**totals.snapshot(),**task_failures.reporting(failures,error)))
 def observe(value):failure_run.observe(value,failure_owner);op.observe(value)
 def relay(value,summary):failure_run.observe(value,failure_owner);report(summary)
 # Passes stop early when fresh server state shows no useful progress. This is
 # a bound on the current run's work, never a percentage of all account quests.
 executor=getattr(session,'battle_executor',None) or getattr(session,'official_battle_executor',None)
 stages_per_pass=9+5*int(resources)+int(auto_farming)+int(auto_farming and resources)+13*int(auto)+int(executor is not None);stage_index=0;current_label='Load quest state'
 def record(label,callback):
  nonlocal stage_index,current_label,profile,spent,credit_spent,error
  job_control.checkpoint();current_label=label
  # The labels here are generated by this module. Removing their pass prefix
  # identifies the SAME task, never infers its RPC safety from text.
  key='quests:'+label.partition(': ')[2]
  if key in failure_run.failed:
   diagnostic=failure_run.failed[key]
   if diagnostic not in failures:failures.append(diagnostic)
   if diagnostic.get('failurePolicy') in ('account-unavailable','reconciliation-required','stop'):error=diagnostic['reason']
   results.append(dict(activity=label,status='blocked',reason='This task failed earlier in this run; not retried'))
   stage_index+=1
   return
  before_crystals=balance(profile,2);before_credits=balance(profile,1);before_ships=balance(profile,19)
  with op.stage(label,stage_index,max(passes*stages_per_pass,stage_index+1)),failure_run.task(key,failure_owner) as frame:
   try:_record(label,callback)
   except Exception as failure:
    op.mark_stage_failed()
    diagnostic=failure_run.describe(label,failure,frame);failures.append(diagnostic);failure_run.failed[key]=diagnostic
    partial=frame['progress'];reported=partial.get('spent',{})
    reported_crystals=reported.get(2,reported.get('2',0)) if isinstance(reported,dict) else 0
    if not frame.get('accounted'):
     spent+=max(0,before_crystals-balance(profile,2),task_failures.amount(partial.get('crystalsSpent')),task_failures.amount(reported_crystals))
     account_costs(partial,before_credits,before_ships)
     receipts=totals.receipts;totals.restore(partial);totals.receipts+=receipts
    details[label]=dict(partial,results=[diagnostic],error=diagnostic['reason'],**{k:v for k,v in diagnostic.items() if k not in ('activity','status','reason')})
    special=getattr(failure,'diagnostic',None)
    if isinstance(failure,questdonations.DonationQuestError) or (type(failure).__module__=='live_controls' and type(failure).__name__=='LiveCommandError'):
     if isinstance(special,dict):details['failureDiagnostic']=dict(stage=label,diagnostic=special)
    message=f"{label}: {diagnostic['reason']}; "+('continuing independent tasks without retrying' if diagnostic['recoverable'] else 'stopped without retrying')
    if not diagnostic['recoverable']:error=message
    if exceeded():error='Observed spending exceeded the configured limit; stopped for review'
    results.append(dict(activity=label,status='failed',reason=message));emit(message,'warning')
    report(dict(current=label,results=list(results),details=dict(details),crystalsSpent=spent,creditsSpent=credit_spent,running=True))
  stage_index+=1
 def _record(label,callback):
  nonlocal profile,spent,credit_spent,error,current_label
  current_label=label
  emit(label)
  report(dict(current=label,results=list(results),details=dict(details),crystalsSpent=spent,creditsSpent=credit_spent,running=True))
  before=balance(profile,2);before_credits=balance(profile,1);before_ships=balance(profile,19)
  value=callback();profile,result=value[:2];result=dict(result);spent+=max(max(0,before-balance(profile,2)),task_failures.amount(result.get('crystalsSpent')))
  account_costs(result,before_credits,before_ships)
  receipts=totals.receipts;totals.restore(result);totals.receipts+=receipts
  failure_run.frames[-1]['accounted']=True
  uncertain=bool(result.get('costUnconfirmed') or result.get('spendingUncertain') or 'crystalsSpent' in result and result['crystalsSpent'] is None or any(r.get('status')=='unverified' for r in result.get('results',[])))
  frame=failure_run.frames[-1];nested=result.get('stageFailures',[]);observed=None
  if (result.get('error') or uncertain) and frame['failure'] is not None and not nested:
   observed=failure_run.describe(label,frame['failure'],frame);nested=[observed]
   result.update(stageFailures=nested,completedWithErrors=True,accountUnavailable=observed['accountUnavailable'],reconciliationNeeded=observed['reconciliationNeeded'],spendingUncertain=observed['spendingUncertain'])
   result.update({k:v for k,v in observed.items() if k not in ('activity','status','reason')})
  failures.extend(f for f in nested if f not in failures)
  details[label]=result;results.append(dict(activity=label,status='needs attention' if result.get('error') or uncertain or result.get('completedWithErrors') else 'finished',reason=result.get('error') or ('Some tasks failed; see stageFailures' if nested else None)))
  if result.get('error') and not (observed and observed['recoverable']) and ('verified quest battles' in label or any(t in result['error'].lower() for t in ('could not be confirmed','did not match','session','without retrying'))):error=result['error']
  if uncertain and not (observed and observed['recoverable']):error=error or 'An action could not be verified; stopped without retrying'
  if result.get('error') and failure_run.writes!=frame['writes']:error=error or 'A task with account mutations failed; reconcile without retrying'
  if result.get('accountUnavailable') or result.get('reconciliationNeeded'):error=result.get('error') or 'Account state requires reconciliation; stopped without retrying'
  if result.get('completedWithErrors'):op.mark_stage_failed()
  if result.get('error') or uncertain:
   op.mark_stage_failed()
   if not nested:failures.append(dict(activity=label,status='failed',reason=result.get('error') or error,recoverable=False,failurePolicy='reconciliation-required' if error else 'reported-error',reconciliationNeeded=bool(error),spendingUncertain=bool(uncertain or error and failure_run.writes!=frame['writes'])))
   failure_run.failed[frame['key']]=nested[0] if nested else failures[-1]
   emit(label+': '+(error or result.get('error') or 'An action could not be verified'),'warning')
  if exceeded():error='Observed spending exceeded the configured limit; stopped for review'
  report(dict(results=list(results),details=dict(details),crystalsSpent=spent,creditsSpent=credit_spent,crystalLimit=crystals,creditLimit=credits,running=True))
 for iteration in range(passes):
  before=signature(session._initial,profile)
  try:
   record(f'Pass {iteration+1}: claim objectives',lambda:objectives.run(session,{},observe,enrich_result=False))
   if error:break
   if questdonations.plans(session._initial,profile):
    record(f'Pass {iteration+1}: surplus-gear donation quests',lambda:questdonations.run(session,{},observe))
    if error:break
   record(f'Pass {iteration+1}: player-level quest requirements',lambda:questlevels.run(session,dict(maxSims=20 if repeat_combat else 1,crystalLimit=max(0,crystals-spent)),observe))
   if error:break
   record(f'Pass {iteration+1}: required campaign first clears',lambda:questmissions.clear_required(session,dict(crystalLimit=max(0,crystals-spent),maxBattles=100 if repeat_combat else 1),observe))
   if error:break
   record(f'Pass {iteration+1}: campaign and Mod Battle quest nodes',lambda:questmissions.run(session,dict(crystalLimit=max(0,crystals-spent),maxSims=20 if repeat_combat else 1),observe))
   if error:break
   if executor is not None:
    record(f'Pass {iteration+1}: verified quest battles',lambda:verified_quest_battles.run(session,executor,max(0,crystals-spent),100 if repeat_combat else 1,observe))
    if error:break
   if auto and bounty_contract_preparation.pending(session._initial,profile):
    record(f'Pass {iteration+1}: Bounty Hunter contract leader preparation',lambda:bounty_contract_preparation.run(session,dict(creditLimit=allowance()),observe))
    if error:break
   ready_label=f'Pass {iteration+1}: ready combat conditions';ready_writes=failure_run.writes
   record(ready_label,lambda:questcombat.run(session,dict(maxBattles=100 if repeat_combat else 1,crystalLimit=max(0,crystals-spent)),lambda value:relay(value,dict(current=value.get('current','Quest combat conditions'),results=list(results),details=dict(details),running=True)),enrich_result=False))
   if error:break
   ready_result=details.get(ready_label,{})
   uncertain=any(ready_result.get(key) for key in ('error','completedWithErrors','costUnconfirmed','spendingUncertain','stageFailures','reconciliationNeeded','accountUnavailable'))
   attempted=ready_result.get('battleAttempted') or ready_result.get('battles') or any(r.get('battleAttempted') or r.get('attemptId') for r in ready_result.get('results',[]))
   reuse_combat=ready_label in details and not uncertain and not attempted and failure_run.writes==ready_writes
   ready_combat_state=combat_signature(session,profile) if reuse_combat else None
   ready_combat_writes=failure_run.writes
   if auto and not getattr(failure_run,'lightspeed_checked',False):
    failure_run.lightspeed_checked=True
    record(f'Pass {iteration+1}: owned Lightspeed tokens',lambda:lightspeed.run(session,dict(legendGoal=goal),observe))
   if auto and not error:record(f'Pass {iteration+1}: owned-material Era level quests',lambda:questera.run(session,{},observe))
   if auto and not error:record(f'Pass {iteration+1}: training lessons',lambda:questtraining.run(session,dict(creditLimit=allowance()),observe))
   if auto and not error:record(f'Pass {iteration+1}: owned-shard promotion lessons',lambda:questpromotions.run(session,{},observe))
   if error:break
   if resources:
    record(f'Pass {iteration+1}: data-card quests',lambda:questpacks.run(session,dict(maxCards=100 if repeat_combat else 1),observe))
    if error:break
    record(f'Pass {iteration+1}: shipment purchase quests',lambda:questshipments.run(session,dict(creditLimit=store_budgets()['1']),observe))
    if error:break
    if queststores.plans(session._initial,profile):
     record(f'Pass {iteration+1}: Guild Store spending quests',lambda:queststores.run(session,dict(tokenLimit=store_budgets().get('17',0)) if 'shopLimits' in payload else {},observe))
     if error:break
    needed=objective_resources.needs(session._initial,profile,goal,include_quests=True)
    record(f'Pass {iteration+1}: objective scavenger',lambda:scavenger.run(session,needed,observe,credit_limit=allowance()))
    if not error:record(f'Pass {iteration+1}: required shipments',lambda:shop.buy(session,dict(limits=store_budgets()),observe,needs=objective_resources.needs(session._initial,profile,goal,include_scrap_inputs=True,include_quests=True)))
   if auto_farming and not error:record(f'Pass {iteration+1}: required material farming',lambda:objective_resources.farm(session,goal,max(0,crystals-spent),observe,include_quests=True))
   if auto_farming and resources and not error:record(f'Pass {iteration+1}: scavenger after farming',lambda:scavenger.run(session,objective_resources.needs(session._initial,profile,goal,include_quests=True),observe,credit_limit=allowance()))
   if error:break
   if auto:
    required={r['base'] for r in objective_resources.requirements(session._initial,profile,goal)} if goal else objectives.unlock_targets(session._initial,profile)
    for planned in unlocks.unlock_quote(session._initial,profile,bases=required)['units']:
     # An earlier unlock may consume the shards or currency assumed by the
     # initial preview. Requote this unit from the latest account state.
     unit=next((row for row in unlocks.unlock_quote(session._initial,profile,bases={planned['base']})['units']
                if row['base']==planned['base'] and row['recipe']==planned['recipe']),None)
     if not unit:continue
     cost=sum(c['quantity'] for c in unit['costs'] if c['currency']==1)
     if unit['base'] not in required or any(c['currency'] not in (1,19) for c in unit['costs']) or cost>allowance() or sum(c['quantity'] for c in unit['costs'] if c['currency']==19)>ship_allowance():continue
     before_credits=balance(profile,1);before_ships=balance(profile,19);before_currency={c['type']:c['quantity'] for c in profile['currencies']};before_materials=traincraft.counts(decode(first(session._initial,5,b'')),5);session.rpc('CraftingRpc','Craft',field(1,unit['recipe']));profile=session.account();debit=before_credits-balance(profile,1);account_costs({},before_credits,before_ships)
     after_materials=traincraft.counts(decode(first(session._initial,5,b'')),5);expected={}
     for c in unit['costs']:expected[c['currency']]=expected.get(c['currency'],0)+c['quantity']
     spent+=max(0,before_currency.get(2,0)-balance(profile,2))
     valid_cost=all(v-balance(profile,k)==expected.get(k,0) for k,v in before_currency.items()) and all(before_materials.get(m['id'],0)-after_materials.get(m['id'],0)==m['quantity'] for m in unit['shards'])
     if debit!=cost or not valid_cost or not any(u['definition']==unit['base'] for u in profile['roster']):error='Quest prerequisite unlock could not be confirmed';break
     emit('Quest prerequisite unlocked · '+unit['name'],'success',[dict(category='Ships' if unit['type']==2 else 'Characters',id=unit['base'],name=unit['name'],quantity=1)],'Rewards')
    if error:break
    if not goal and questgear.ready_investment(session._initial,profile,allowance()):
     record(f'Pass {iteration+1}: owned-material gear investments',lambda:questgear.run_investments(session,dict(creditLimit=allowance()),observe))
     if error:break
    record(f'Pass {iteration+1}: prerequisite upgrades',lambda:upgrades.run(session,dict(legendGoal=goal or 'QUESTS',creditLimit=min(max(0,balance(profile,1)-modquests.credit_reserve(session._initial,profile)),allowance()) if resources else allowance()),observe))
    if auto and not error:record(f'Pass {iteration+1}: ability-rank quest upgrades',lambda:questskills.run(session,dict(creditLimit=max(0,allowance()-modquests.credit_reserve(session._initial,profile))),observe))
    if auto and not error:record(f'Pass {iteration+1}: gear action quests',lambda:questgear.run(session,dict(creditLimit=max(0,allowance()-modquests.credit_reserve(session._initial,profile))),observe))
    if auto and not error:record(f'Pass {iteration+1}: mod enhancement quests',lambda:questmodlevels.run(session,dict(creditLimit=max(0,allowance()-modquests.credit_reserve(session._initial,profile))),observe,enrich_result=False))
    if auto and not error:record(f'Pass {iteration+1}: mod slicing quests',lambda:modquests.run(session,dict(creditLimit=allowance()),observe))
    if auto and not error:record(f'Pass {iteration+1}: ship quest upgrades',lambda:fleet.quest_upgrades(session,dict(shipCreditLimit=ship_allowance()),observe))
    if auto and not error:record(f'Pass {iteration+1}: owned-shard collection quests',lambda:questcollection.run(session,dict(creditLimit=allowance(),shipCreditLimit=ship_allowance()),observe))
   if error:break
   if reuse_combat and failure_run.writes==ready_combat_writes and combat_signature(session,profile)==ready_combat_state:
    record(f'Pass {iteration+1}: special combat conditions',lambda:(profile,dict(results=[dict(activity='Combat condition scan',status='skipped',reason='The earlier scan attempted no battle and its account inputs are unchanged')],skipped=True,crystalsSpent=0)))
   else:
    record(f'Pass {iteration+1}: special combat conditions',lambda:questcombat.run(session,dict(maxBattles=100 if repeat_combat else 1,crystalLimit=max(0,crystals-spent)),lambda value:relay(value,dict(current=value.get('current','Special combat objectives'),results=list(results),details=dict(details,combat=value),crystalsSpent=spent,creditsSpent=credit_spent,running=True)),enrich_result=False))
   if error:break
   # Automatic resource mode also completes dailies; manual legacy mode keeps its credit boundary.
   activity_steps=['events','arena','eraArena']+(['coliseum'] if getattr(getattr(session,'_smart_snapshot',None),'coliseum_selected',True) else [])+(['dailies'] if resources else [])
   # Smart owns its explicitly selected activities, including their budgets.
   # Standalone Complete Quests still runs its own activity pass.
   if not hasattr(failure_run,'smart_steps'):
    record(f'Pass {iteration+1}: Daily, Arena and event objectives',lambda:smart.run(session,dict(steps=activity_steps,galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,eventsRoutine=False,autoUpgrades=auto,upgradeCreditLimit=allowance(),dailyCreditLimit=daily_allowance(),shipCreditLimit=ship_allowance(),crystalLimit=max(0,crystals-spent),autoResources=resources),lambda value:relay(value,dict(current=value.get('current','Quest activities'),results=list(results),details=dict(details),crystalsSpent=spent,creditsSpent=credit_spent,running=True))))
   if error:break
   record(f'Pass {iteration+1}: claim newly completed objectives',lambda:objectives.run(session,{},observe,enrich_result=False))
   if signature(session._initial,profile)==before:reason='No further quest progress was possible with current resources, unlocks and supported conditions';break
  except Exception as failure:
   if isinstance(failure,questdonations.DonationQuestError) or (type(failure).__module__=='live_controls' and type(failure).__name__=='LiveCommandError'):
    diagnostic=getattr(failure,'diagnostic',None)
    if isinstance(diagnostic,dict):details['failureDiagnostic']=dict(stage=current_label,diagnostic=diagnostic)
   diagnostic=failure_run.describe(current_label,failure,dict(failure=None,writes=failure_run.writes))
   failures.append(diagnostic)
   details[current_label]=dict(details.get(current_label,{}),error=diagnostic['reason'],**{k:v for k,v in diagnostic.items() if k not in ('activity','status','reason')})
   detail=diagnostic['reason']
   error=f'{current_label}: {detail}; stopped without retrying';emit(error,'warning');break
 remaining=[q for q in objectives.overview(session._initial,profile['serverTime']) if not q['claimed'] and not q.get('passGated')]
 if failures and not error:reason='Some quest tasks failed; independent tasks continued and failed tasks were not retried'
 result=dict(results=results,details=details,complete=not (remaining or error or failures or profile.get('pendingReconciliation')),remaining=remaining,conditions=questcombat.conditions(session._initial,profile),crystalsSpent=spent,creditsSpent=credit_spent,shipCreditsSpent=ship_spent,dailyShipmentCreditsSpent=daily_spent,crystalLimit=crystals,creditLimit=credits,running=False,error=error,reason=reason,**totals.snapshot(),**task_failures.reporting(failures,error))
 profile,result=task_failures.finalize(session,profile,result,lambda:finish_snapshot(session,profile))
 if result.get('completedWithErrors') or result.get('error') or result.get('reconciliationNeeded') or profile.get('pendingReconciliation'):
  result['complete']=False
 return profile,result
