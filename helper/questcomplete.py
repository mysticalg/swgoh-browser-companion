import refill_policy
"""Bounded repeated quest passes, fresh progress checks and shared spending limits."""
from protocol import field,account_snapshot,finish_snapshot
import objectives,upgrades,unlocks,smart,questcombat,events
from farming import balance
import credit_policy as credit_policy
from operation_log import emit

def signature(initial,profile):return tuple((q['id'],q['current'],q['claimed'],tuple((t.get('id'),t.get('current'),t.get('claimed')) for t in q.get('tasks',[]))) for q in objectives.overview(initial,profile['serverTime']))
def run(session,payload,progress):
 if set(payload)-{'crystalLimit','creditLimit','autoUpgrades','legendGoal','maxPasses'}:raise ValueError('Unknown quest completion option')
 crystals=refill_policy.limit(payload.get('crystalLimit',refill_policy.AUTO));credits=credit_policy.validate(payload.get('creditLimit',credit_policy.FULL),1);auto=payload.get('autoUpgrades',False);passes=payload.get('maxPasses',3)
 if type(auto)!=bool or type(passes)!=int or not 1<=passes<=5:raise ValueError('Set valid quest spending limits and pass count')
 profile=account_snapshot(session);spent=0;credit_spent=0;results=[];details={};error=None;reason=None
 def record(label,callback):
  nonlocal profile,spent,credit_spent,error
  emit(label)
  progress(dict(current=label,results=list(results),details=dict(details),crystalsSpent=spent,creditsSpent=credit_spent,running=True))
  before=balance(profile,2);before_credits=balance(profile,1)
  value=callback();profile,result=value[:2];spent+=max(max(0,before-balance(profile,2)),result.get('crystalsSpent',0));credit_spent+=max(0,before_credits-balance(profile,1))
  details[label]=result;results.append(dict(activity=label,status='needs attention' if result.get('error') else 'incomplete' if result.get('requiresGameplay') else 'finished',reason=result.get('error')))
  if result.get('error') and any(t in result['error'].lower() for t in ('could not be confirmed','did not match','session','without retrying')):error=result['error']
  if crystals!=refill_policy.AUTO and spent>crystals or credits!=credit_policy.FULL and credit_spent>credits:error='Observed spending exceeded the configured limit; stopped for review'
  progress(dict(results=list(results),details=dict(details),crystalsSpent=spent,creditsSpent=credit_spent,crystalLimit=crystals,creditLimit=credits,running=True))
 for iteration in range(passes):
  before=signature(session._initial,profile)
  try:
   record(f'Pass {iteration+1}: claim objectives',lambda:objectives.run(session,{},lambda _:None,enrich_result=False))
   if error:break
   if auto:
    required=objectives.unlock_targets(session._initial,profile)
    for unit in unlocks.unlock_quote(session._initial,profile)['units']:
     cost=sum(c['quantity'] for c in unit['costs'] if c['currency']==1)
     if unit['base'] not in required or any(c['currency']!=1 for c in unit['costs']) or cost>credit_policy.remaining(credits,profile,1,credit_spent):continue
     before_credits=balance(profile,1);session.rpc('CraftingRpc','Craft',field(1,unit['recipe']));profile=session.account();debit=before_credits-balance(profile,1);credit_spent+=max(0,debit)
     if debit!=cost or not any(u['definition']==unit['base'] for u in profile['roster']):error='Quest prerequisite unlock could not be confirmed';break
    if error:break
    record(f'Pass {iteration+1}: prerequisite upgrades',lambda:upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=credit_policy.after_spending(credits,credit_spent)),lambda _:None))
   if error:break
   record(f'Pass {iteration+1}: special combat conditions',lambda:questcombat.run(session,dict(maxBattles=100),lambda value:progress(dict(current=value.get('current','Special combat objectives'),results=list(results),details=dict(details,combat=value),crystalsSpent=spent,creditsSpent=credit_spent,running=True)),enrich_result=False))
   if error:break
   # Dailies resource purchases use credits; keep them out of this separately budgeted quest action.
   record(f'Pass {iteration+1}: eligible event simulations',lambda:events.run_events(session,event_filter=lambda row:events.is_marquee(row) and events.marquee_needed(session._initial,profile['serverTime']),claim_rewards=False,crystal_limit=refill_policy.AUTO if crystals==refill_policy.AUTO else max(0,crystals-spent)))
   if error:break
   record(f'Pass {iteration+1}: claim newly completed objectives',lambda:objectives.run(session,{},lambda _:None,enrich_result=False))
   if signature(session._initial,profile)==before:reason='No further quest progress was possible with current resources, unlocks and supported conditions';break
  except Exception:error='A quest action could not be confirmed; stopped without retrying';break
 profile=account_snapshot(session)
 remaining=[q for q in objectives.overview(session._initial,profile['serverTime']) if not q['claimed']]
 return finish_snapshot(session,profile),dict(complete=not remaining,results=results,details=details,remaining=remaining,conditions=questcombat.conditions(session._initial,profile),crystalsSpent=spent,creditsSpent=credit_spent,crystalLimit=crystals,creditLimit=credits,running=False,error=error,reason=reason)
