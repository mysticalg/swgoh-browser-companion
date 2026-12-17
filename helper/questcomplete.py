"""Bounded repeated quest passes, fresh progress checks and shared spending limits."""
import hashlib,energy_refills
from protocol import field,decode,first,account_snapshot,finish_snapshot
import traincraft
import objectives,upgrades,unlocks,smart,questcombat
import objective_resources,scavenger,shop
import modquests,questmodlevels,fleet,questmissions,questlevels,questshipments,queststores,questdonations,questcollection,questskills,questgear,lightspeed,questpacks,questera,questtraining,questpromotions
import verified_quest_battles,challenge_quests,arena
from farming import balance
from operation_log import emit
import operation_progress as op

def signature(initial,profile):
 quests=tuple((q['id'],q['current'],q['claimed'],tuple((t.get('id'),t.get('current'),t.get('claimed')) for t in q.get('tasks',[]))) for q in objectives.overview(initial,profile['serverTime'],include_daily=True) if not q.get('passGated'))
 inventory=hashlib.sha256(b''.join(initial.get(5,[]))).digest()
 return quests,inventory
@energy_refills.configured
def run(session,payload,progress):
 if set(payload)-({'crystalLimit','creditLimit','autoUpgrades','legendGoal','maxPasses','autoResources','autoFarming','prioritizeQuests','repeatCombat'}|energy_refills.KEYS):raise ValueError('Unknown quest completion option')
 crystals=payload.get('crystalLimit',0);credits=payload.get('creditLimit',0);resources=payload.get('autoResources',True);auto=payload.get('autoUpgrades',resources);auto_farming=payload.get('autoFarming',False);passes=payload.get('maxPasses',3)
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
 if type(crystals)!=int or not 0<=crystals<=100000 or type(credits)!=int or not 0<=credits<=10**12 or type(auto)!=bool or type(passes)!=int or not 1<=passes<=5:raise ValueError('Set valid quest spending limits and pass count')
 goal=payload.get('legendGoal','')
 if goal and goal not in {g['id'] for g in smart.legends.GOALS}:raise ValueError('Choose a supported objective')
 profile=account_snapshot(session)
 if resources and 'creditLimit' not in payload:credits=10**12
 spent=0;credit_spent=0;results=[];details={};error=None;reason=None
 # Passes stop early when fresh server state shows no useful progress. This is
 # a bound on the current run's work, never a percentage of all account quests.
 executor=getattr(session,'battle_executor',None) or getattr(session,'official_battle_executor',None)
 stages_per_pass=11+5*int(resources)+int(auto_farming)+int(auto_farming and resources)+12*int(auto)+int(executor is not None);stage_index=0;current_label='Load quest state'
 def record(label,callback):
  nonlocal stage_index
  with op.stage(label,stage_index,max(passes*stages_per_pass,stage_index+1)):_record(label,callback)
  stage_index+=1
 def _record(label,callback):
  nonlocal profile,spent,credit_spent,error,current_label
  import live_controls
  profile=live_controls.boundary(session,profile)
  manual_before=getattr(session,'_manual_crystals_spent',0)
  current_label=label
  emit(label)
  progress(dict(current=label,results=list(results),details=dict(details),crystalsSpent=spent,creditsSpent=credit_spent,running=True))
  before=balance(profile,2);before_credits=balance(profile,1)
  value=callback();profile,result=value[:2]
  manual_spent=getattr(session,'_manual_crystals_spent',0)-manual_before
  spent+=max(max(0,before-balance(profile,2)-manual_spent),result.get('crystalsSpent',0))
  credit_receipt=result.get('spent',{});reported_credits=credit_receipt.get(1,credit_receipt.get('1',0)) if isinstance(credit_receipt,dict) else 0
  credit_spent+=max(0,before_credits-balance(profile,1),result.get('creditsSpent',0),reported_credits)
  details[label]=result;results.append(dict(activity=label,status='needs attention' if result.get('error') else 'finished',reason=result.get('error')))
  if result.get('error') and ('verified quest battles' in label or any(t in result['error'].lower() for t in ('could not be confirmed','did not match','session','without retrying'))):error=result['error']
  if spent>crystals or credit_spent>credits:error='Observed spending exceeded the configured limit; stopped for review'
  progress(dict(results=list(results),details=dict(details),crystalsSpent=spent,creditsSpent=credit_spent,crystalLimit=crystals,creditLimit=credits,running=True))
 for iteration in range(passes):
  before=signature(session._initial,profile)
  try:
   record(f'Pass {iteration+1}: claim objectives',lambda:objectives.run(session,{},op.observe,enrich_result=False))
   if error:break
   if challenge_quests.targets(session._initial,profile['serverTime']):
    record(f'Pass {iteration+1}: exact challenge quest tiers',lambda:challenge_quests.run(session,{},op.observe,enrich_result=False))
    if error:break
   if questdonations.plans(session._initial,profile):
    record(f'Pass {iteration+1}: surplus-gear donation quests',lambda:questdonations.run(session,{},op.observe))
    if error:break
   record(f'Pass {iteration+1}: player-level quest requirements',lambda:questlevels.run(session,dict(maxSims=20 if repeat_combat else 1,crystalLimit=max(0,crystals-spent)),op.observe))
   if error:break
   record(f'Pass {iteration+1}: required campaign first clears',lambda:questmissions.clear_required(session,dict(crystalLimit=max(0,crystals-spent),maxBattles=100 if repeat_combat else 1),op.observe))
   if error:break
   record(f'Pass {iteration+1}: campaign and Mod Battle quest nodes',lambda:questmissions.run(session,dict(crystalLimit=max(0,crystals-spent),maxSims=20 if repeat_combat else 1),op.observe))
   if error:break
   if executor is not None:
    record(f'Pass {iteration+1}: verified quest battles',lambda:verified_quest_battles.run(session,executor,max(0,crystals-spent),100,op.observe))
    if error:break
   record(f'Pass {iteration+1}: ready combat conditions',lambda:questcombat.run(session,dict(maxBattles=100 if repeat_combat else 1,crystalLimit=max(0,crystals-spent)),lambda value:progress(dict(current=value.get('current','Quest combat conditions'),results=list(results),details=dict(details),running=True)),enrich_result=False))
   if error:break
   if auto:record(f'Pass {iteration+1}: owned Lightspeed tokens',lambda:lightspeed.run(session,dict(legendGoal=goal),op.observe))
   if auto and not error:record(f'Pass {iteration+1}: owned-material Era level quests',lambda:questera.run(session,{},op.observe))
   if auto and not error:record(f'Pass {iteration+1}: training lessons',lambda:questtraining.run(session,dict(creditLimit=max(0,credits-credit_spent)),op.observe))
   if auto and not error:record(f'Pass {iteration+1}: owned-shard promotion lessons',lambda:questpromotions.run(session,{},op.observe))
   if error:break
   if resources:
    record(f'Pass {iteration+1}: data-card quests',lambda:questpacks.run(session,dict(maxCards=100 if repeat_combat else 1),op.observe))
    if error:break
    record(f'Pass {iteration+1}: shipment purchase quests',lambda:questshipments.run(session,dict(creditLimit=max(0,credits-credit_spent)),op.observe))
    if error:break
    if queststores.plans(session._initial,profile):
     record(f'Pass {iteration+1}: Guild Store spending quests',lambda:queststores.run(session,{},op.observe))
     if error:break
    needed=objective_resources.needs(session._initial,profile,goal,include_quests=True)
    record(f'Pass {iteration+1}: objective scavenger',lambda:scavenger.run(session,needed,op.observe,credit_limit=max(0,credits-credit_spent)))
    if not error:record(f'Pass {iteration+1}: required shipments',lambda:shop.buy(session,dict(limits={**objective_resources.limits(profile,energy_refills.shopping_allowance(max(0,crystals-spent))),'1':min(balance(profile,1),max(0,credits-credit_spent))}),op.observe,needs=objective_resources.needs(session._initial,profile,goal,include_scrap_inputs=True,include_quests=True)))
   if auto_farming and not error:record(f'Pass {iteration+1}: required material farming',lambda:objective_resources.farm(session,goal,max(0,crystals-spent),op.observe,include_quests=True))
   if auto_farming and resources and not error:record(f'Pass {iteration+1}: scavenger after farming',lambda:scavenger.run(session,objective_resources.needs(session._initial,profile,goal,include_quests=True),op.observe,credit_limit=max(0,credits-credit_spent)))
   if error:break
   if auto:
    required={r['base'] for r in objective_resources.requirements(session._initial,profile,goal)} if goal else objectives.unlock_targets(session._initial,profile)
    for unit in unlocks.unlock_quote(session._initial,profile,bases=required)['units']:
     cost=sum(c['quantity'] for c in unit['costs'] if c['currency']==1)
     if unit['base'] not in required or any(c['currency'] not in (1,19) for c in unit['costs']) or cost>credits-credit_spent:continue
     before_credits=balance(profile,1);before_currency={c['type']:c['quantity'] for c in profile['currencies']};before_materials=traincraft.counts(decode(first(session._initial,5,b'')),5);session.rpc('CraftingRpc','Craft',field(1,unit['recipe']));profile=session.account();debit=before_credits-balance(profile,1);credit_spent+=max(0,debit)
     after_materials=traincraft.counts(decode(first(session._initial,5,b'')),5);expected={c['currency']:c['quantity'] for c in unit['costs']}
     valid_cost=all(v-balance(profile,k)==expected.get(k,0) for k,v in before_currency.items()) and all(before_materials.get(m['id'],0)-after_materials.get(m['id'],0)==m['quantity'] for m in unit['shards'])
     if debit!=cost or not valid_cost or not any(u['definition']==unit['base'] for u in profile['roster']):error='Quest prerequisite unlock could not be confirmed';break
     emit('Quest prerequisite unlocked · '+unit['name'],'success',[dict(category='Ships' if unit['type']==2 else 'Characters',id=unit['base'],name=unit['name'],quantity=1)],'Rewards')
    if error:break
    if not goal and questgear.ready_investment(session._initial,profile,max(0,credits-credit_spent)):
     record(f'Pass {iteration+1}: owned-material gear investments',lambda:questgear.run_investments(session,dict(creditLimit=max(0,credits-credit_spent)),op.observe))
     if error:break
    record(f'Pass {iteration+1}: prerequisite upgrades',lambda:upgrades.run(session,dict(legendGoal=goal or 'QUESTS',creditLimit=min(max(0,balance(profile,1)-modquests.credit_reserve(session._initial,profile)),max(0,credits-credit_spent)) if resources else max(0,credits-credit_spent)),op.observe))
    if auto and not error:record(f'Pass {iteration+1}: ability-rank quest upgrades',lambda:questskills.run(session,dict(creditLimit=max(0,min(balance(profile,1),credits-credit_spent)-modquests.credit_reserve(session._initial,profile))),op.observe))
    if auto and not error:record(f'Pass {iteration+1}: gear action quests',lambda:questgear.run(session,dict(creditLimit=max(0,min(balance(profile,1),credits-credit_spent)-modquests.credit_reserve(session._initial,profile))),op.observe))
    if auto and not error:record(f'Pass {iteration+1}: mod enhancement quests',lambda:questmodlevels.run(session,dict(creditLimit=max(0,min(balance(profile,1),credits-credit_spent)-modquests.credit_reserve(session._initial,profile))),op.observe,enrich_result=False))
    if auto and not error:record(f'Pass {iteration+1}: mod slicing quests',lambda:modquests.run(session,dict(creditLimit=max(0,credits-credit_spent)),op.observe))
    if auto and not error:record(f'Pass {iteration+1}: ship quest upgrades',lambda:fleet.quest_upgrades(session,{},op.observe))
    if auto and not error:record(f'Pass {iteration+1}: owned-shard collection quests',lambda:questcollection.run(session,dict(creditLimit=max(0,credits-credit_spent),shipCreditLimit=balance(profile,19)),op.observe))
   if error:break
   record(f'Pass {iteration+1}: special combat conditions',lambda:questcombat.run(session,dict(maxBattles=100 if repeat_combat else 1,crystalLimit=max(0,crystals-spent)),lambda value:progress(dict(current=value.get('current','Special combat objectives'),results=list(results),details=dict(details,combat=value),crystalsSpent=spent,creditsSpent=credit_spent,running=True)),enrich_result=False))
   if error:break
   # Automatic resource mode also completes dailies; manual legacy mode keeps its credit boundary.
   if arena.quest_run_needed(session,profile):record(f'Pass {iteration+1}: required free Arena quests',lambda:arena.run(session,dict(maxBattles=5,questOnly=True),op.observe))
   if error:break
   record(f'Pass {iteration+1}: Daily, Arena and event objectives',lambda:smart.run(session,dict(steps=['events','coliseum','eraArena']+(['dailies'] if resources else []),crystalLimit=max(0,crystals-spent)),lambda value:progress(dict(current=value.get('current','Quest activities'),results=list(results),details=dict(details),crystalsSpent=spent,creditsSpent=credit_spent,running=True))))
   if error:break
   record(f'Pass {iteration+1}: claim newly completed objectives',lambda:objectives.run(session,{},op.observe,enrich_result=False))
   if signature(session._initial,profile)==before:reason='No further quest progress was possible with current resources, unlocks and supported conditions';break
  except Exception as failure:
   if isinstance(failure,questdonations.DonationQuestError) or (type(failure).__module__=='live_controls' and type(failure).__name__=='LiveCommandError'):
    diagnostic=getattr(failure,'diagnostic',None)
    if isinstance(diagnostic,dict):details['failureDiagnostic']=dict(stage=current_label,diagnostic=diagnostic)
   detail=str(failure)[:180] if isinstance(failure,(ValueError,RuntimeError)) else type(failure).__name__
   error=f'{current_label}: {detail}; stopped without retrying';emit(error,'warning');break
 remaining=[q for q in objectives.overview(session._initial,profile['serverTime']) if not q['claimed'] and not q.get('passGated')]
 return finish_snapshot(session,profile),dict(results=results,details=details,remaining=remaining,conditions=questcombat.public_conditions(questcombat.conditions(session._initial,profile)),crystalsSpent=spent,creditsSpent=credit_spent,crystalLimit=crystals,creditLimit=credits,running=False,error=error,reason=reason)
