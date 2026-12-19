import refill_policy
"""Sequential account routines with one shared crystal allowance and visible blocked steps."""
import gzip,json
from pathlib import Path
from protocol import decode,first,text
import activities,events,free_rewards,conquest,farming,shop,guild
import legends
import upgrades,campaigns,arena,objectives
import fleet,coliseum
import credit_policy
from rewards import RewardTotals
with gzip.open(Path(__file__).with_name('relic-targets.json.gz'),'rt',encoding='utf8') as f:RELICS=json.load(f)
STEPS=['free','quests','dailies','arena','campaigns','events','conquest','relics','farming','shop','raids','ships','coliseum']

def relic_plan(initial,profile):
 materials={text(decode(r),1):first(decode(r),2) for r in decode(first(initial,5,b'')).get(5,[])};nodes=farming.nodes(initial,profile);offers=shop.offers(initial,profile);rows=[]
 for target in RELICS:
  matches=[n for n in nodes if target['name'] in farming.DROPS.get(n['id'],[]) and not n['blocked']]
  rows.append(dict(**target,owned=materials.get(target['id'],0),nodes=[dict(id=n['id'],cost=n['cost'],energyType=n['energyType'],name=n['name']) for n in sorted(matches,key=lambda n:(n['cost'],n['id']))],shopOffers=sum(o.get('iconId')==target['id'] for o in offers),source='Cleared farming node' if matches else 'No direct cleared farming node; check earned event/raid rewards, shop or scavenger conversion'))
 return rows

def run(session,payload,progress):
 if set(payload)-{'steps','crystalLimit','shopLimits','farmNode','relicStock','conquestShare','legendGoal','autoUpgrades','upgradeCreditLimit','shipCreditLimit','dailyCreditLimit'}:raise ValueError('Unknown Smart complete setting')
 goal=payload.get('legendGoal','')
 if goal and goal not in {g['id'] for g in legends.GOALS}:raise ValueError('Choose a supported Galactic Legend')
 auto=payload.get('autoUpgrades',False);upgrade_limit=credit_policy.validate(payload.get('upgradeCreditLimit',credit_policy.FULL),1)
 if type(auto)!=bool or auto and not goal:raise ValueError('Select a Legend goal and valid upgrade credit limit')
 steps=payload.get('steps',STEPS);raw_budget=refill_policy.limit(payload.get('crystalLimit',refill_policy.AUTO));budget=0 if raw_budget==refill_policy.AUTO else raw_budget;stock=payload.get('relicStock',100);share=payload.get('conquestShare',50)
 if not isinstance(steps,list) or any(s not in STEPS for s in steps) or len(set(steps))!=len(steps):raise ValueError('Choose supported Smart complete activities')
 if type(stock)!=int or not 1<=stock<=10000 or type(share)!=int or not 0<=share<=100:raise ValueError('Invalid crystal limit, Conquest share or relic stock target')
 limits=credit_policy.shop_limits(payload.get('shopLimits',{}),shop.CURRENCIES.values())
 ship_limit=credit_policy.validate(payload.get('shipCreditLimit',credit_policy.FULL),19)
 daily_limit=credit_policy.validate(payload.get('dailyCreditLimit',credit_policy.FULL),1)
 profile=session.account();spent=0;results=[];details={};totals=RewardTotals();error=None
 def emit(current=None):progress(dict(results=list(results),details=dict(details),current=current,crystalsSpent=spent,crystalLimit=raw_budget,running=True,**totals.snapshot()))
 def energy_allowance():return refill_policy.AUTO if raw_budget==refill_policy.AUTO else allowance()
 def allowance():return min(max(0,budget-spent),farming.balance(profile,2))
 def stage(label,callback):
  nonlocal profile,spent,error
  before=farming.balance(profile,2);emit(label)
  try:
   value=callback();profile,result=value[:2];details[label]=result
   if len(value)>2:details[label+' reward claims']=value[2]
   reported=result.get('crystalsSpent',result.get('spent',0))
   if isinstance(reported,dict):reported=reported.get(2,reported.get('2',0))
   debit=max(0,before-farming.balance(profile,2));spent+=max(debit,reported if isinstance(reported,int) else 0)
   previous_receipts=totals.receipts;totals.restore(result);totals.receipts+=previous_receipts
   uncertain=any(r.get('status')=='unverified' for r in result.get('results',[]))
   problem=result.get('error');results.append(dict(activity=label,status='needs attention' if problem or uncertain else 'finished',reason=problem))
   if uncertain or problem and any(t in problem.lower() for t in ('could not be confirmed','did not match','session','without retrying')):error=problem or 'An action could not be verified; stopped before more spending'
   if raw_budget!=refill_policy.AUTO and spent>budget:error='Observed crystal spending exceeded the allowance; stopped for review'
  except Exception:
   error=f'{label} could not be confirmed; stopped before continuing';results.append(dict(activity=label,status='unverified',reason=error))
  emit(label)
 def daily_calls():
  nonlocal profile
  rows=[]
  for callback in (activities.run_challenge_dailies,activities.run_arena_daily,activities.run_coliseum_daily,activities.run_galactic_war_daily):
   profile,extra=callback(session);rows+=extra
   if any(r.get('status')=='unverified' for r in extra):break
  return profile,dict(results=rows)
 if 'free' in steps:stage('Free rewards and inbox',lambda:free_rewards.claim_all_free(session))
 if not error and auto:stage('Legend prerequisite upgrades',lambda:upgrades.run(session,dict(legendGoal=goal,creditLimit=upgrade_limit),lambda _:None))
 if not error and 'dailies' in steps:stage('Daily battles and Galactic War',daily_calls)
 if not error and 'ships' in steps:
  fleet_limits=dict(limits);fleet_limits['2']=min(fleet_limits.get('2',0),allowance())
  stage('Ship blueprints and upgrades',lambda:fleet.run(session,dict(shipCreditLimit=ship_limit,shopLimits=fleet_limits),lambda _:None))
 if not error and 'coliseum' in steps:stage('Coliseum quest attempts',lambda:coliseum.run(session,dict(maxBattles=10),lambda _:None))
 if not error and 'events' in steps:stage('Eligible events',lambda:events.run_events(session,crystal_limit=energy_allowance()))
 if not error and 'arena' in steps:stage('Squad and Fleet Arena',lambda:arena.run(session,dict(maxBattles=5),lambda _:None))
 if not error and goal:
  plan,candidates=legends.priorities(session._initial,profile,goal);details['Galactic Legend goal']=dict(results=[dict(activity=r['name'],status='complete' if r['met'] else r['next'],reason=f"{r['current']} / {r['target']} {r['kind']}") for r in plan['requirements']])
  # Goal farming takes priority over generic farming and Conquest crystal refills.
  for kind in (1,3,5):
   node=next((n for n in candidates if n['energyType']==kind),None)
   if not node:continue
   stage('Legend prerequisite: '+node['unit'],lambda node=node:farming.run(session,dict(nodeId=node['id'],crystalLimit=energy_allowance(),maxSims=100),lambda _:None))
   if error:break
  results.append(dict(activity=plan['name']+' goal',status='unlocked' if plan['unlocked'] else 'in progress',reason=f"{plan['met']} / {plan['total']} prerequisites met. Remaining upgrades and locked journey tiers are shown in the goal panel."))
 if not error and 'conquest' in steps:
  conquest_budget=refill_policy.AUTO if raw_budget==refill_policy.AUTO else min(allowance(),budget*share//100) if 'farming' in steps or 'relics' in steps else allowance()
  stage('Conquest',lambda:conquest.execute(session,dict(crystalLimit=conquest_budget,maxBattles=500),lambda _:None,'run'))
 if not error and 'relics' in steps:
  targets=relic_plan(session._initial,profile);details['Relic material sources']=targets
  for kind in (5,1,3,6):
   candidates=[(r,n) for r in targets if r['owned']<stock for n in r['nodes'] if n['energyType']==kind]
   if not candidates:continue
   target,node=min(candidates,key=lambda pair:(pair[0]['owned']/stock,pair[1]['cost'],pair[0]['id']))
   stage('Relic farming: '+target['name'],lambda node=node:farming.run(session,dict(nodeId=node['id'],crystalLimit=energy_allowance(),maxSims=1000),lambda _:None))
   if error:break
  unavailable=[r['name'] for r in targets if not r['nodes']]
  if unavailable:results.append(dict(activity='High relic materials',status='source required',reason='No direct cleared farming node: '+', '.join(unavailable)))
 if not error and 'farming' in steps and payload.get('farmNode'):
  stage('Selected farming target',lambda:farming.run(session,dict(nodeId=payload['farmNode'],crystalLimit=energy_allowance(),maxSims=1000),lambda _:None))
 elif not error and 'farming' in steps:results.append(dict(activity='Selected farming target',status='not configured',reason='Choose a cleared node under Farming'))
 if not error and 'campaigns' in steps:stage('Campaign three-star clears',lambda:campaigns.run(session,dict(crystalLimit=energy_allowance(),maxBattles=1000),lambda _:None))
 if not error and 'dailies' in steps:stage('Remaining daily objectives',lambda:(lambda v:(v[0],dict(results=v[1])))(activities.run_resource_dailies(session,credit_limit=daily_limit)))
 if not error and 'shop' in steps:
  fleet_spend=details.get('Ship blueprints and upgrades',{}).get('spent',{})
  shop_limits={k:credit_policy.after_spending(v,fleet_spend.get(int(k),fleet_spend.get(str(k),0))) for k,v in limits.items()};shop_limits['2']=min(shop_limits.get('2',0),allowance())
  stage('Shop purchases',lambda:shop.buy(session,dict(limits=shop_limits),lambda _:None))
 if not error and 'raids' in steps:
  stage('Earned raid rewards',lambda:guild.claim_rewards(session,{},lambda _:None))
  results.append(dict(activity='Raid battles and guild deployments',status='manual review required',reason='Raid battles are not implemented. Territory deployments require a reviewed guild target and roster.'))
 if not error:stage('Final reward pickup',lambda:free_rewards.claim_all_free(session))
 if not error and 'quests' in steps:
  from questcomplete import run as complete_quests
  used_upgrade_credits=details.get('Legend prerequisite upgrades',{}).get('creditsSpent',0)
  stage('Quests and achievements',lambda:complete_quests(session,dict(crystalLimit=energy_allowance(),creditLimit=credit_policy.after_spending(upgrade_limit,used_upgrade_credits),autoUpgrades=auto,maxPasses=3),lambda _:None))
  pending_objectives=[o for o in objectives.overview(session._initial,profile['serverTime']) if not o['claimed']]
  results.append(dict(activity='Unfinished quests and achievements',status='incomplete' if pending_objectives else 'finished',reason=f'{len(pending_objectives)} objectives still need progress. See the objective checklist for requirements.'))
 pending=[d['description'] for d in profile.get('dailies',[]) if not d.get('claimed')]
 if pending:results.append(dict(activity='Remaining dailies',status='incomplete',reason='; '.join(pending)))
 return profile,dict(results=results,details=details,crystalsSpent=spent,crystalLimit=raw_budget,running=False,error=error,**totals.snapshot())
