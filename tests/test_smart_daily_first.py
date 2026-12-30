"""Selected dailies precede optional account work and share the run's snapshots."""
import copy,unittest
from contextlib import ExitStack
from unittest.mock import patch
from test_smart_two_snapshots import MixedFixture,KEY,IDENTIFIER
import actions,smart,activities,farming,account_updates,events
from protocol import field,decode,first

class Session:
 def __init__(self):
  self._initial={};self.profile=dict(allyCode='411234815',serverTime=1,level=85,currencies=[dict(type=2,quantity=1000),dict(type=1,quantity=10000)],energy=[],dailies=[],roster=[])
 def account(self):return copy.deepcopy(self.profile)

class DailyFirstTests(unittest.TestCase):
 def patches(self,stack,session,order):
  def result(name,rows=False):
   def run(*args,**kwargs):
    order.append(name);return session.account(),[] if rows else dict(results=[],error=None)
   return run
  stack.enter_context(patch.object(smart.free_rewards,'claim_all_free',side_effect=result('daily rewards')))
  for name in ('run_resource_dailies','run_challenge_dailies','run_arena_daily','run_coliseum_daily','run_galactic_war_daily'):
   stack.enter_context(patch.object(smart.activities,name,side_effect=result(name,True)))
  stack.enter_context(patch.object(smart.modmanage,'run',side_effect=result('mods')))
  stack.enter_context(patch.object(smart.lightspeed,'run',side_effect=result('upgrades')))
  stack.enter_context(patch.object(smart.campaigns,'priority_run',side_effect=result('campaigns')))
  # These fixtures test ordering outside Events and have no RPC transport.
  stack.enter_context(patch.object(events,'run_events',side_effect=lambda *a,**k:(session.account(),dict(results=[],error=None),dict(results=[]))))

 def test_dailies_are_first_before_mods_free_upgrades_and_campaigns(self):
  session=Session();order=[]
  with ExitStack() as stack:
   self.patches(stack,session,order)
   _,result=smart.run(session,dict(galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,steps=['manageMods','free','campaigns','dailies'],autoUpgrades=True,autoResources=False,crystalLimit=1000),lambda _:None)
  self.assertIsNone(result['error'],result)
  daily_end=order.index('run_galactic_war_daily')
  self.assertLess(daily_end,order.index('mods'));self.assertLess(daily_end,order.index('campaigns'))
  self.assertNotIn('upgrades',order) # Daily-only scope excludes unrelated Lightspeed token upgrades.
  self.assertEqual(next(iter(result['details'])),'Daily objectives first')
  self.assertEqual(order.count('run_resource_dailies'),1);self.assertEqual(order.count('run_challenge_dailies'),1)
  self.assertNotIn('Daily battles and Galactic War',result['details']);self.assertNotIn('Remaining daily objectives',result['details'])
  self.assertNotIn('Free rewards and inbox',result['details'])

 def test_unselected_dailies_do_not_run(self):
  session=Session();order=[]
  with ExitStack() as stack:
   self.patches(stack,session,order)
   _,result=smart.run(session,dict(galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,steps=['manageMods','free'],autoResources=False),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(order,['mods','daily rewards'])
  self.assertNotIn('Daily objectives first',result['details'])

 def test_pending_era_daily_uses_only_needed_attempts_before_optional_work(self):
  session=Session();order=[]
  session.profile['dailies']=[dict(id='daily_complete_squad_arena_battle_level_85',description='Finish 1 Era Arena battle',current=0,target=1,claimed=False)]
  def era(session,payload,progress):
   order.append('era daily');session.profile['dailies'][0]['current']=1
   return session.account(),dict(results=[],error=None)
  with ExitStack() as stack:
   self.patches(stack,session,order)
   arena=stack.enter_context(patch.object(smart.era_arena,'run',side_effect=era))
   _,result=smart.run(session,dict(galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,steps=['manageMods','dailies'],autoResources=False),lambda _:None)
  self.assertIsNone(result['error']);arena.assert_called_once()
  self.assertEqual(arena.call_args.args[1],dict(maxBattles=1));self.assertLess(order.index('era daily'),order.index('mods'))

 def test_daily_card_fallback_is_bounded_to_daily_and_never_counts_ally_points_as_crystals(self):
  session=Session();order=[]
  session.profile['dailies']=[dict(id='daily_open_pack_level_85',description='Open 1 Data Card in the Store',current=0,target=1,claimed=False)]
  def cards(session,progress,previous=None):
   order.append('daily card');session.profile['dailies'][0]['current']=1
   return session.account(),dict(results=[],cards=1,spent=250,error=None)
  with ExitStack() as stack:
   self.patches(stack,session,order)
   stack.enter_context(patch.object(smart.activities,'bronzium_quote',return_value=dict(available=True,cards=40)))
   purchase=stack.enter_context(patch.object(smart.activities,'spend_ally_points',side_effect=cards))
   _,result=smart.run(session,dict(galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,steps=['dailies','manageMods'],autoResources=False,crystalLimit=1000),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['crystalsSpent'],0)
  self.assertEqual(purchase.call_args.kwargs['previous'],dict(budget=250));self.assertLess(order.index('daily card'),order.index('mods'))

 def test_unverified_daily_stops_before_optional_mutations(self):
  session=Session();order=[]
  with ExitStack() as stack:
   self.patches(stack,session,order)
   stack.enter_context(patch.object(smart.activities,'run_challenge_dailies',return_value=(session.account(),[dict(activity='Challenge',status='unverified')])))
   _,result=smart.run(session,dict(galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,steps=['dailies','manageMods','campaigns'],autoResources=False),lambda _:None)
  self.assertIsNotNone(result['error']);self.assertNotIn('mods',order);self.assertNotIn('campaigns',order)

 def test_low_level_training_uses_only_one_daily_step_and_respects_upgrade_toggle(self):
  for enabled in (False,True):
   with self.subTest(upgrades=enabled):
    session=Session();order=[];session.profile.update(level=46,roster=[dict(definition='fixture',level=3,gear=2)])
    session.profile['dailies']=[dict(id='daily_train_character',description='Train a single character',current=0,target=1,claimed=False)]
    def train(session,payload,progress,**kwargs):
     session.profile['dailies'][0]['current']=1;session.profile['currencies'][1]['quantity']-=10
     return session.account(),dict(results=[dict(status='upgraded')],creditsSpent=10,error=None)
    with ExitStack() as stack:
     self.patches(stack,session,order)
     stack.enter_context(patch.dict(events.UNITS,{'fixture':dict(type=1)}))
     quoted=stack.enter_context(patch.object(smart.upgrades,'quotes',return_value=[dict(kind='training',credits=10)]))
     trained=stack.enter_context(patch.object(smart.upgrades,'run',side_effect=train))
     _,result=smart.run(session,dict(galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,steps=['dailies'],autoResources=False,autoUpgrades=enabled,upgradeCreditLimit=25),lambda _:None)
    self.assertIsNone(result['error'],result)
    if enabled:
     trained.assert_called_once();self.assertEqual(trained.call_args.kwargs['requirements'],[dict(base='fixture',name='fixture',kind='level',target=4)])
     self.assertEqual(trained.call_args.kwargs['max_actions'],1);self.assertEqual(trained.call_args.args[1]['creditLimit'],25)
     self.assertEqual(result['details']['Daily objectives first']['creditsSpent'],10)
    else:trained.assert_not_called();quoted.assert_not_called()

 def test_daily_gear_slot_has_exact_counter_and_does_not_admit_promotion_quotes(self):
  session=Session();order=[];session.profile['roster']=[dict(definition='fixture',level=10,gear=2)]
  session.profile['dailies']=[dict(id='daily_slot_equipment',description='Fill 1 Character Gear slot(s)',current=0,target=1,claimed=False)]
  def equip(session,payload,progress,**kwargs):
   session.profile['dailies'][0]['current']=1
   return session.account(),dict(results=[dict(status='upgraded')],creditsSpent=0,error=None)
  with ExitStack() as stack:
   self.patches(stack,session,order)
   stack.enter_context(patch.dict(events.UNITS,{'fixture':dict(type=1)}))
   stack.enter_context(patch.object(smart.upgrades,'quotes',return_value=[dict(kind='star',credits=0),dict(kind='gear-slot',credits=0)]))
   equipped=stack.enter_context(patch.object(smart.upgrades,'run',side_effect=equip))
   _,result=smart.run(session,dict(galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,steps=['dailies'],autoResources=False,autoUpgrades=True,upgradeCreditLimit=25),lambda _:None)
  self.assertIsNone(result['error']);equipped.assert_called_once()
  self.assertEqual(equipped.call_args.kwargs['requirements'],[dict(base='fixture',name='fixture',kind='gear',target=3,slotCounter=True,questCounter=dict(id='daily_slot_equipment',current=0,target=1))])
  self.assertEqual(equipped.call_args.kwargs['max_actions'],1)

 def test_daily_hard_battles_use_only_cleared_hard_route_and_daily_count(self):
  session=Session();order=[];session.profile['energy']=[dict(type=1,current=100)];session.profile['currencies'].append(dict(type=15,quantity=100))
  session.profile['dailies']=[dict(id='daily_complete_hard_mission',description='Finish 2 Hard battles',current=0,target=2,claimed=False)]
  def farm(session,payload,progress,enrich_result=False):
   session.profile['dailies'][0]['current']=2
   return session.account(),dict(results=[],sims=2,spent=0,error=None)
  nodes=[dict(id=id,name=id,energyType=1,cost=cost,blocked=None,refill=None) for id,cost in (('normal',6),('hard',12))]
  with ExitStack() as stack:
   self.patches(stack,session,order)
   stack.enter_context(patch.dict(farming.MISSIONS,{'normal':dict(campaign='C01L',difficulty=4),'hard':dict(campaign='C01L',difficulty=5)}))
   stack.enter_context(patch.object(farming,'nodes',return_value=nodes))
   simulated=stack.enter_context(patch.object(farming,'run',side_effect=farm))
   _,result=smart.run(session,dict(galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,steps=['dailies'],autoResources=False,crystalLimit=1000),lambda _:None)
  self.assertIsNone(result['error']);simulated.assert_called_once()
  self.assertEqual(simulated.call_args.args[1],dict(nodeId='hard',maxSims=2,crystalLimit=1000))

 def test_native_daily_energy_refill_and_reward_claim_keep_two_snapshots(self):
  daily='daily_spend_600_energy_level_85'
  class DailyEnergy(MixedFixture):
   def __init__(self):super().__init__();self.stored={1:0};self.daily_energy=0
   def initial(self):
    initial=super().initial();initial[21]=[field(1,daily)+field(2,self.daily_energy)+field(3,12)+field(4,int(self.claimed))]
    return initial
   def rpc(self,service,method,payload=b''):
    response=super().rpc(service,method,payload)
    if method=='RedeemGrindTicketsMulti':
     entry=decode(first(decode(payload),1,b''));self.daily_energy+=6*first(entry,2,1)
    return response
  session=DailyEnergy()
  mission=dict(cap='',cooldown='',cost=[dict(type=8,id='PVE',minQuantity=6,maxQuantity=6)],conditionalCost=False,campaign='C01L',map='M01',node='N01',mission='mission',difficulty=4,grind=True,nameKey='fixture')
  def nodes(initial,profile):return [dict(id=KEY,name='Daily route',energyType=1,cost=6,blocked=None,refill=farming.refill_quote(initial,1,profile['serverTime']))]
  with patch.object(account_updates,'publish'),patch.object(account_updates,'operation_scope',return_value='daily-first-native'),patch.dict(farming.MISSIONS,{KEY:mission}),patch.object(farming,'nodes',side_effect=nodes),patch.dict(smart.free_rewards.CATALOGUE,{'energy':[]}),patch('quest_history.record_claims',return_value=0):
   _,result=smart.run(session,dict(galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,steps=['dailies'],crystalLimit=1000,autoEnergyRefills=True,energyRefillMax=50,cantinaRefillMax=100,autoResources=False),lambda _:None)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.calls.count('GetInitialData'),2);self.assertEqual(session.calls.count('RefreshEnergy'),1)
  self.assertEqual(result['crystalsSpent'],50);self.assertEqual(result['snapshotStats']['fallbacks'],0)
  self.assertTrue(session.claimed);self.assertEqual(session.daily_energy,12)
  self.assertEqual(result['details']['Daily objectives first']['sims'],2)

 def test_daily_only_crystals_reach_daily_attempt_but_not_optional_campaign(self):
  session=Session();order=[];daily_limits=[];campaign_limits=[]
  session.profile['dailies']=[dict(id='daily_complete_squad_arena_battle_level_85',description='Finish 1 Era Arena battle',current=0,target=1,claimed=False)]
  def daily(session,progress,*,crystal_limit):
   daily_limits.append(crystal_limit);session.profile['currencies'][0]['quantity']-=50;session.profile['dailies'][0]['current']=1
   return session.account(),dict(results=[],crystalsSpent=50,error=None)
  def campaign(session,payload,progress):
   campaign_limits.append(payload['crystalLimit']);return session.account(),dict(results=[],error=None)
  with ExitStack() as stack:
   self.patches(stack,session,order)
   stack.enter_context(patch.object(smart.era_arena,'daily',side_effect=daily))
   stack.enter_context(patch.object(smart.campaigns,'priority_run',side_effect=campaign))
   _,result=smart.run(session,dict(galacticWarRoutine=False,coliseumRoutine=False,merrickRoutine=False,steps=['dailies','campaigns'],autoResources=False,crystalLimit=450,dailyCrystalSpendingOnly=True),lambda _:None)
  self.assertEqual(daily_limits,[450]);self.assertEqual(campaign_limits,[0]);self.assertEqual(result['crystalsSpent'],50);self.assertIsNone(result['error'])

if __name__=='__main__':unittest.main()
