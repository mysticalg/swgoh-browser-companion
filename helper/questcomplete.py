"""Bounded repeated quest passes, fresh progress checks and shared spending limits."""
from protocol import field,account_snapshot,finish_snapshot
import objectives,upgrades,unlocks,smart,questcombat
import objective_resources,scavenger,shop
from farming import balance
from operation_log import emit

def signature(initial,profile):return tuple((q['id'],q['current'],q['claimed'],tuple((t.get('id'),t.get('current'),t.get('claimed')) for t in q.get('tasks',[]))) for q in objectives.overview(initial,profile['serverTime']))
def run(session,payload,progress):
 if set(payload)-{'crystalLimit','creditLimit','autoUpgrades','legendGoal','maxPasses','autoResources'}:raise ValueError('Unknown quest completion option')
 crystals=payload.get('crystalLimit',0);credits=payload.get('creditLimit',0);resources=payload.get('autoResources',True);auto=resources or payload.get('autoUpgrades',False);passes=payload.get('maxPasses',3)
 if type(resources)!=bool:raise ValueError('Invalid automatic resource option')
 if type(crystals)!=int or not 0<=crystals<=100000 or type(credits)!=int or not 0<=credits<=10**12 or type(auto)!=bool or type(passes)!=int or not 1<=passes<=5:raise ValueError('Set valid quest spending limits and pass count')
 goal=payload.get('legendGoal','')
 if goal and goal not in {g['id'] for g in smart.legends.GOALS}:raise ValueError('Choose a supported objective')
 profile=account_snapshot(session)
 if resources:credits=10**12
 spent=0;credit_spent=0;results=[];details={};error=None;reason=None
 def record(label,callback):
  nonlocal profile,spent,credit_spent,error
  emit(label)
  progress(dict(current=label,results=list(results),details=dict(details),crystalsSpent=spent,creditsSpent=credit_spent,running=True))
  before=balance(profile,2);before_credits=balance(profile,1)
  value=callback();profile,result=value[:2];spent+=max(max(0,before-balance(profile,2)),result.get('crystalsSpent',0));credit_spent+=max(0,before_credits-balance(profile,1))
  details[label]=result;results.append(dict(activity=label,status='needs attention' if result.get('error') else 'finished',reason=result.get('error')))
  if result.get('error') and any(t in result['error'].lower() for t in ('could not be confirmed','did not match','session','without retrying')):error=result['error']
  if spent>crystals or credit_spent>credits:error='Observed spending exceeded the configured limit; stopped for review'
  progress(dict(results=list(results),details=dict(details),crystalsSpent=spent,creditsSpent=credit_spent,crystalLimit=crystals,creditLimit=credits,running=True))
 for iteration in range(passes):
  before=signature(session._initial,profile)
  try:
   record(f'Pass {iteration+1}: claim objectives',lambda:objectives.run(session,{},lambda _:None,enrich_result=False))
   if error:break
   if auto:
    if resources:
     needed=objective_resources.needs(session._initial,profile,goal)
     record(f'Pass {iteration+1}: objective scavenger',lambda:scavenger.run(session,needed,lambda _:None))
     if not error:record(f'Pass {iteration+1}: required shipments',lambda:shop.buy(session,dict(limits=objective_resources.limits(profile,max(0,crystals-spent))),lambda _:None,needs=objective_resources.needs(session._initial,profile,goal,include_scrap_inputs=True)))
     if error:break
    required={r['base'] for r in objective_resources.requirements(session._initial,profile,goal)} if goal else objectives.unlock_targets(session._initial,profile)
    for unit in unlocks.unlock_quote(session._initial,profile)['units']:
     cost=sum(c['quantity'] for c in unit['costs'] if c['currency']==1)
     if unit['base'] not in required or any(c['currency']!=1 for c in unit['costs']) or cost>credits-credit_spent:continue
     before_credits=balance(profile,1);session.rpc('CraftingRpc','Craft',field(1,unit['recipe']));profile=session.account();debit=before_credits-balance(profile,1);credit_spent+=max(0,debit)
     if debit!=cost or not any(u['definition']==unit['base'] for u in profile['roster']):error='Quest prerequisite unlock could not be confirmed';break
    if error:break
    record(f'Pass {iteration+1}: prerequisite upgrades',lambda:upgrades.run(session,dict(legendGoal=goal or 'QUESTS',creditLimit=max(0,credits-credit_spent)),lambda _:None))
   if error:break
   record(f'Pass {iteration+1}: special combat conditions',lambda:questcombat.run(session,dict(maxBattles=100),lambda value:progress(dict(current=value.get('current','Special combat objectives'),results=list(results),details=dict(details,combat=value),crystalsSpent=spent,creditsSpent=credit_spent,running=True)),enrich_result=False))
   if error:break
   # Dailies resource purchases use credits; keep them out of this separately budgeted quest action.
   record(f'Pass {iteration+1}: campaign, Arena and event objectives',lambda:smart.run(session,dict(steps=['events','arena','coliseum'],crystalLimit=max(0,crystals-spent)),lambda value:progress(dict(current=value.get('current','Quest activities'),results=list(results),details=dict(details),crystalsSpent=spent,creditsSpent=credit_spent,running=True))))
   if error:break
   record(f'Pass {iteration+1}: claim newly completed objectives',lambda:objectives.run(session,{},lambda _:None,enrich_result=False))
   if signature(session._initial,profile)==before:reason='No further quest progress was possible with current resources, unlocks and supported conditions';break
  except Exception:error='A quest action could not be confirmed; stopped without retrying';break
 remaining=[q for q in objectives.overview(session._initial,profile['serverTime']) if not q['claimed']]
 return finish_snapshot(session,profile),dict(results=results,details=details,remaining=remaining,conditions=questcombat.conditions(session._initial,profile),crystalsSpent=spent,creditsSpent=credit_spent,crystalLimit=crystals,creditLimit=credits,running=False,error=error,reason=reason)
