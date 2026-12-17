import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import smart
import questcomplete
from contextlib import ExitStack
class Session:
 def __init__(self):self.profile=dict(allyCode='411234815',currencies=[dict(type=2,quantity=1000)],dailies=[]);self._initial={}
 def account(self):return self.profile

class SmartTests(unittest.TestCase):
 def test_exact_challenge_quests_run_without_requiring_daily_or_general_event_steps(self):
  for enabled in (False,True):
   session=Session();session.profile.update(serverTime=1,roster=[]);value=(session.profile,dict(results=[]))
   with self.subTest(quests=enabled),ExitStack() as stack:
    for module,name in ((smart.objectives,'run'),(smart.questcombat,'run'),(questcomplete,'run'),(smart.free_rewards,'claim_all_free'),(smart.modquests,'run'),(smart.fleet,'quest_upgrades'),(smart.questcollection,'run')):stack.enter_context(patch.object(module,name,return_value=value))
    stack.enter_context(patch.object(smart.objectives,'overview',return_value=[]))
    stack.enter_context(patch.object(smart.challenge_quests,'targets',return_value=[dict(id='exact')]))
    exact=stack.enter_context(patch.object(smart.challenge_quests,'run',return_value=value))
    _,result=smart.run(session,dict(steps=['quests'] if enabled else [],autoResources=False,autoFarming=False,autoUpgrades=False,crystalLimit=0),lambda _:None)
   self.assertIsNone(result['error'])
   if enabled:
    exact.assert_called_once();self.assertFalse(exact.call_args.kwargs['enrich_result']);self.assertIn('Exact challenge quest tiers',result['details'])
   else:exact.assert_not_called()
 def test_required_arena_quests_run_when_optional_arena_is_disabled(self):
  for steps in ([],['quests'],['quests','arena']):
   session=Session();session.profile.update(serverTime=1,roster=[]);value=(session.profile,dict(results=[]))
   with self.subTest(steps=steps),ExitStack() as stack:
    for module,name in ((smart.objectives,'run'),(smart.questcombat,'run'),(questcomplete,'run'),(smart.free_rewards,'claim_all_free'),(smart.modquests,'run'),(smart.fleet,'quest_upgrades'),(smart.questcollection,'run')):stack.enter_context(patch.object(module,name,return_value=value))
    stack.enter_context(patch.object(smart.objectives,'overview',return_value=[]))
    stack.enter_context(patch.object(smart.challenge_quests,'targets',return_value=[]))
    stack.enter_context(patch.object(smart.arena,'quest_run_needed',return_value=True))
    required=stack.enter_context(patch.object(smart.arena,'run',return_value=value))
    _,result=smart.run(session,dict(steps=steps,autoResources=False,autoFarming=False,autoUpgrades=False,crystalLimit=0),lambda _:None)
   self.assertIsNone(result['error'])
   if steps:
    required.assert_called_once()
    self.assertEqual(required.call_args.args[1].get('questOnly',False),'arena' not in steps)
   else:required.assert_not_called()

 def test_farmed_quest_shards_activate_and_resume_combat_without_enabling_disabled_farming(self):
  import unlocks
  for enabled in (False,True):
   s=Session();s.profile.update(serverTime=1,roster=[]);s.profile['currencies']+=[dict(type=1,quantity=1000)]
   value=(s.profile,dict(results=[]));order=[];earned={'shards':False,'owned':False}
   with self.subTest(farming=enabled),ExitStack() as stack:
    for module,name in ((smart.free_rewards,'claim_all_free'),(smart.modquests,'run'),(smart.fleet,'quest_upgrades'),(smart.questcollection,'run'),(smart.scavenger,'run'),(smart.shop,'buy'),(smart.lightspeed,'run'),(questcomplete,'run')):stack.enter_context(patch.object(module,name,return_value=value))
    upgrades=stack.enter_context(patch.object(smart.upgrades,'run',return_value=value))
    stack.enter_context(patch.object(smart.modquests,'credit_reserve',return_value=0))
    stack.enter_context(patch.object(smart.objectives,'overview',return_value=[]))
    stack.enter_context(patch.object(smart.objectives,'unlock_targets',return_value={'GREEDO'}))
    stack.enter_context(patch.object(smart.objective_resources,'needs',return_value={}))
    def farm(*args,**kwargs):order.append('farm');earned['shards']=True;return value
    farming=stack.enter_context(patch.object(smart.objective_resources,'farm',side_effect=farm))
    stack.enter_context(patch.object(unlocks,'unlock_quote',side_effect=lambda *a,**k:dict(count=int(earned['shards'] and not earned['owned']))))
    def activate(*args,**kwargs):order.append('activate');earned['owned']=True;return s.profile,dict(results=[],unlocked=1,creditsSpent=100)
    activation=stack.enter_context(patch.object(unlocks,'unlock_available',side_effect=activate))
    def combat(*args,**kwargs):order.append('combat-after' if earned['owned'] else 'combat-before');return value
    stack.enter_context(patch.object(smart.questcombat,'run',side_effect=combat))
    _,result=smart.run(s,dict(steps=['quests'],autoUpgrades=True,autoResources=True,autoFarming=enabled,prioritizeQuests=False,upgradeCreditLimit=200,shipCreditLimit=0,crystalLimit=0),lambda _:None)
   self.assertIsNone(result['error'],result)
   if enabled:
    self.assertLess(order.index('farm'),order.index('activate'));self.assertLess(order.index('activate'),order.index('combat-after'))
    self.assertEqual(activation.call_args.kwargs['credit_limit'],200)
    self.assertEqual(upgrades.call_args.args[1]['creditLimit'],100)
   else:farming.assert_not_called();activation.assert_not_called();self.assertNotIn('combat-after',order)
 def test_quest_prerequisite_activation_precedes_battles_and_obeys_remaining_limits(self):
  import unlocks
  for enabled in (False,True):
   s=Session();s.profile.update(serverTime=1,roster=[]);s.profile['currencies']+=[dict(type=1,quantity=1000),dict(type=19,quantity=500)]
   value=(s.profile,dict(results=[]));order=[]
   with self.subTest(upgrades=enabled),ExitStack() as stack:
    for module,name in ((smart.free_rewards,'claim_all_free'),(smart.modquests,'run'),(smart.fleet,'quest_upgrades'),(smart.questcollection,'run'),(questcomplete,'run')):stack.enter_context(patch.object(module,name,return_value=value))
    stack.enter_context(patch.object(smart.lightspeed,'run',return_value=(s.profile,dict(results=[],creditsSpent=30))))
    stack.enter_context(patch.object(smart.upgrades,'run',return_value=value))
    stack.enter_context(patch.object(smart.objectives,'overview',return_value=[]))
    stack.enter_context(patch.object(smart.objectives,'unlock_targets',return_value={'GREEDO'}))
    previews=[]
    def quote(initial,profile,**kwargs):previews.append(profile);return dict(count=1)
    stack.enter_context(patch.object(unlocks,'unlock_quote',side_effect=quote))
    def activate(*args,**kwargs):order.append('activate');return (s.profile,dict(results=[],creditsSpent=20))
    activation=stack.enter_context(patch.object(unlocks,'unlock_available',side_effect=activate))
    def combat(*args,**kwargs):order.append('combat');return value
    stack.enter_context(patch.object(smart.questcombat,'run',side_effect=combat))
    _,result=smart.run(s,dict(steps=['quests'],autoUpgrades=enabled,autoResources=False,autoFarming=False,upgradeCreditLimit=200,shipCreditLimit=70),lambda _:None)
   self.assertIsNone(result['error'],result)
   if enabled:
    self.assertLess(order.index('activate'),order.index('combat'))
    self.assertEqual(activation.call_args.kwargs['credit_limit'],170)
    self.assertEqual(activation.call_args.kwargs['ship_credit_limit'],70)
    self.assertEqual(smart.farming.balance(previews[0],1),170)
   else:activation.assert_not_called()
 def test_journey_activation_uses_remaining_account_allowances_and_upgrade_toggle(self):
  import unlocks
  for enabled in (False,True):
   session=Session();session.profile.update(serverTime=1,level=85)
   session.profile['currencies']+=[dict(type=1,quantity=500),dict(type=19,quantity=200)]
   value=(session.profile,dict(results=[]))
   with patch.object(smart.events,'run_events',return_value=value),patch.object(smart.lightspeed,'run',return_value=(session.profile,dict(results=[],creditsSpent=30))),patch.object(unlocks,'unlock_quote',return_value=dict(count=1)),patch.object(unlocks,'unlock_available',return_value=(session.profile,dict(results=[],creditsSpent=20))) as activate:
    _,result=smart.run(session,dict(steps=['events'],autoUpgrades=enabled,upgradeCreditLimit=100,shipCreditLimit=50),lambda _:None)
   self.assertIsNone(result['error'],result)
   if enabled:
    self.assertEqual(activate.call_args.kwargs['credit_limit'],70)
    self.assertEqual(activate.call_args.kwargs['ship_credit_limit'],50)
    self.assertIn('JEDIKNIGHTREVAN',activate.call_args.kwargs['bases'])
   else:activate.assert_not_called()

 def test_explicit_credit_and_ship_caps_survive_automatic_resource_mode(self):
  s=Session();s.profile.update(level=85,serverTime=1);s.profile['currencies']+=[dict(type=1,quantity=1000),dict(type=19,quantity=500)]
  caps=[];value=(s.profile,dict(results=[]))
  def upgrade(session,payload,*a):
   caps.append(payload['creditLimit']);return s.profile,dict(results=[],creditsSpent=min(50,payload['creditLimit']))
  with ExitStack() as stack:
   for module,name in ((smart.questcombat,'run'),(smart.free_rewards,'claim_all_free'),(smart.modquests,'run'),(smart.questmodlevels,'run'),(smart.questskills,'run'),(smart.questgear,'run'),(smart.questcollection,'run'),(smart.questshipments,'run'),(smart.scavenger,'run'),(questcomplete,'run')):stack.enter_context(patch.object(module,name,return_value=value))
   stack.enter_context(patch.object(smart.objective_resources,'needs',return_value={}))
   stack.enter_context(patch.object(smart.modquests,'credit_reserve',return_value=0))
   stack.enter_context(patch.object(smart.upgrades,'run',side_effect=upgrade))
   eraquest=stack.enter_context(patch.object(smart.questera,'run',return_value=value))
   training=stack.enter_context(patch.object(smart.questtraining,'run',return_value=value))
   promotions=stack.enter_context(patch.object(smart.questpromotions,'run',return_value=value))
   shipquest=stack.enter_context(patch.object(smart.fleet,'quest_upgrades',return_value=(s.profile,dict(results=[],shipCreditsSpent=10))))
   fleet=stack.enter_context(patch.object(smart.fleet,'run',return_value=value))
   _,result=smart.run(s,dict(steps=['quests','ships'],autoResources=True,autoUpgrades=True,autoFarming=False,prioritizeQuests=True,autoEnergyRefills=False,upgradeCreditLimit=100,shipCreditLimit=40),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(caps,[100,50])
  eraquest.assert_called_once()
  training.assert_called_once();self.assertEqual(training.call_args.args[1]['creditLimit'],100)
  promotions.assert_called_once()
  self.assertEqual(shipquest.call_args.args[1]['shipCreditLimit'],40);self.assertEqual(fleet.call_args.args[1]['shipCreditLimit'],30)
 def test_gear_action_quests_use_remaining_upgrade_credits_with_farming_disabled(self):
  for enabled in (False,True):
   s=Session();s.profile.update(serverTime=1);s.profile['currencies'].append(dict(type=1,quantity=1000));value=(s.profile,dict(results=[]))
   with ExitStack() as stack:
    for module,name in ((smart.questcombat,'run'),(smart.free_rewards,'claim_all_free'),(smart.modquests,'run'),(smart.fleet,'quest_upgrades'),(smart.questcollection,'run'),(questcomplete,'run')):stack.enter_context(patch.object(module,name,return_value=value))
    stack.enter_context(patch.object(smart.modquests,'credit_reserve',return_value=20))
    stack.enter_context(patch.object(smart.upgrades,'run',return_value=(s.profile,dict(results=[],creditsSpent=50))))
    stack.enter_context(patch.object(smart.questskills,'run',return_value=(s.profile,dict(results=[],creditsSpent=30))))
    gear=stack.enter_context(patch.object(smart.questgear,'run',return_value=value))
    stack.enter_context(patch.object(smart.objectives,'overview',return_value=[]))
    stack.enter_context(patch.object(smart.objective_resources,'farm',side_effect=AssertionError('No farming')))
    _,r=smart.run(s,dict(steps=['quests'],prioritizeQuests=True,autoUpgrades=enabled,autoResources=False,autoFarming=False,upgradeCreditLimit=200),lambda _:None)
   self.assertIsNone(r['error'],r)
   if enabled:self.assertEqual(gear.call_args.args[1],dict(creditLimit=100))
   else:gear.assert_not_called()
 def test_ability_quests_follow_upgrade_toggle_and_share_remaining_credits_without_farming(self):
  for enabled in (False,True):
   s=Session();s.profile.update(serverTime=1);s.profile['currencies'].append(dict(type=1,quantity=1000));value=(s.profile,dict(results=[]))
   with self.subTest(upgrades=enabled),ExitStack() as stack:
    for module,name in ((smart.questcombat,'run'),(smart.free_rewards,'claim_all_free'),(smart.modquests,'run'),(smart.fleet,'quest_upgrades'),(smart.questcollection,'run'),(questcomplete,'run')):stack.enter_context(patch.object(module,name,return_value=value))
    stack.enter_context(patch.object(smart.modquests,'credit_reserve',return_value=20))
    stack.enter_context(patch.object(smart.upgrades,'run',return_value=(s.profile,dict(results=[],creditsSpent=50))))
    skills=stack.enter_context(patch.object(smart.questskills,'run',return_value=value))
    stack.enter_context(patch.object(smart.objectives,'overview',return_value=[]))
    stack.enter_context(patch.object(smart.objective_resources,'farm',side_effect=AssertionError('Farming disabled')))
    _,r=smart.run(s,dict(steps=['quests'],prioritizeQuests=True,autoUpgrades=enabled,autoResources=False,autoFarming=False,upgradeCreditLimit=200),lambda _:None)
   self.assertIsNone(r['error'],r);self.assertEqual(r['crystalsSpent'],0)
   if enabled:self.assertEqual(skills.call_args.args[1],dict(creditLimit=130))
   else:skills.assert_not_called()
 def test_collection_unlocks_follow_upgrade_toggle_and_remaining_credit_budget_without_farming(self):
  for enabled in (False,True):
   s=Session();s.profile.update(serverTime=1);s.profile['currencies']+=[dict(type=1,quantity=1000),dict(type=19,quantity=500)]
   value=(s.profile,dict(results=[]));unlocked=(s.profile,dict(results=[],unlocked=1,creditsSpent=100))
   with self.subTest(upgrades=enabled),ExitStack() as stack:
    for module,name in ((smart.questcombat,'run'),(smart.free_rewards,'claim_all_free'),(smart.modquests,'run')):stack.enter_context(patch.object(module,name,return_value=value))
    stack.enter_context(patch.object(smart.fleet,'quest_upgrades',return_value=(s.profile,dict(results=[],shipCreditsSpent=30))))
    stack.enter_context(patch.object(smart.modquests,'credit_reserve',return_value=20))
    complete=stack.enter_context(patch.object(questcomplete,'run',return_value=value))
    stack.enter_context(patch.object(smart.upgrades,'run',return_value=(s.profile,dict(results=[],creditsSpent=50))))
    collection=stack.enter_context(patch.object(smart.questcollection,'run',return_value=unlocked))
    stack.enter_context(patch.object(smart.objectives,'overview',return_value=[]))
    stack.enter_context(patch.object(smart.objective_resources,'farm',side_effect=AssertionError('Farming disabled')))
    _,result=smart.run(s,dict(steps=['quests'],prioritizeQuests=True,autoUpgrades=enabled,autoResources=False,autoFarming=False,upgradeCreditLimit=200,shipCreditLimit=70),lambda _:None)
   self.assertIsNone(result['error'],result)
   if enabled:
    self.assertEqual(collection.call_args.args[1],dict(creditLimit=130,shipCreditLimit=40))
    self.assertIn('Quest progress after collection',result['details']);self.assertFalse(complete.call_args.args[1]['autoFarming'])
   else:collection.assert_not_called()
 def test_shipment_quests_run_after_ready_quests_only_when_material_purchases_are_enabled(self):
  for enabled in (False,True):
   s=Session();s.profile.update(serverTime=1);s.profile['currencies'].append(dict(type=1,quantity=1000));value=(s.profile,dict(results=[]));order=[]
   with self.subTest(resources=enabled),ExitStack() as stack:
    stack.enter_context(patch.object(smart.questcombat,'run',return_value=value))
    stack.enter_context(patch.object(questcomplete,'run',side_effect=lambda *a:(order.append('quests') or value)))
    stack.enter_context(patch.object(smart.free_rewards,'claim_all_free',return_value=value))
    stack.enter_context(patch.object(smart.modquests,'credit_reserve',return_value=300))
    shipments=stack.enter_context(patch.object(smart.questshipments,'run',side_effect=lambda *a:(order.append('shipments') or value)))
    _,result=smart.run(s,dict(steps=['quests'],autoResources=enabled,autoUpgrades=False,autoFarming=False,prioritizeQuests=True),lambda _:None)
   self.assertIsNone(result['error']);self.assertEqual(result['crystalsSpent'],0)
   self.assertEqual(order,['quests','shipments'] if enabled else ['quests'])
   if enabled:self.assertEqual(shipments.call_args.args[1]['creditLimit'],700)
   else:shipments.assert_not_called()
 def test_low_level_refills_share_the_remaining_run_crystal_budget(self):
  session=Session();session.profile['level']=7;allowances=[]
  def campaigns(s,payload,*args,**kwargs):
   allowances.append(('campaigns',payload['crystalLimit']));s.profile['currencies'][0]['quantity']-=50
   return s.profile,dict(results=[],crystalsSpent=50)
  def level(s,profile,payload,*args,**kwargs):
   allowances.append(('leveling',payload['crystalLimit']));s.profile['currencies'][0]['quantity']-=100
   return s.profile,dict(results=[],crystalsSpent=100)
  with patch.object(smart.campaigns,'run',side_effect=campaigns),patch.object(smart.campaigns,'level_player',side_effect=level):
   _,result=smart.run(session,dict(steps=['campaigns'],crystalLimit=150),lambda _:None)
  self.assertEqual(allowances,[('campaigns',150),('leveling',100)]);self.assertEqual(result['crystalsSpent'],150);self.assertIsNone(result['error'])
 def test_disabled_low_level_upgrades_are_explained_and_not_silently_enabled(self):
  session=Session();session.profile['level']=7;empty=(session.profile,dict(results=[]))
  with patch.object(smart.campaigns,'run',return_value=empty),patch.object(smart.campaigns,'level_player',return_value=empty),patch.object(smart.upgrades,'run') as upgrades:
   _,result=smart.run(session,dict(steps=['campaigns'],crystalLimit=0,autoUpgrades=False),lambda _:None)
  upgrades.assert_not_called();row=next(r for r in result['results'] if r['activity']=='Owned-material character upgrades')
  self.assertEqual(row['status'],'skipped');self.assertIn('disabled',row['reason'])
 def test_grand_arena_and_tb_are_separate_selected_steps_before_quest_energy_use(self):
  s=Session();value=(s.profile,dict(results=[]));order=[]
  with patch.object(smart.grand_arena,'run',side_effect=lambda *a:(order.append('gac') or value)),patch.object(smart.territory,'auto_deploy_tb',side_effect=lambda *a:(order.append('tb') or value)):
   _,result=smart.run(s,dict(steps=['gac','tb'],crystalLimit=0),lambda _:None)
  self.assertEqual(order,['gac','tb']);self.assertIsNone(result['error']);self.assertEqual(result['crystalsSpent'],0)
 def test_prioritize_quests_runs_quest_pass_before_other_energy_stages_and_skips_resources(self):
  s=Session();s.profile['serverTime']=1;value=(s.profile,dict(results=[]));
  with ExitStack() as stack:
   combat=stack.enter_context(patch.object(smart.questcombat,'run',return_value=value))
   quest=stack.enter_context(patch.object(questcomplete,'run',return_value=value))
   stack.enter_context(patch.object(smart.objectives,'overview',return_value=[]))
   for module,name in ((smart.objective_resources,'needs'),(smart.objective_resources,'farm'),(smart.scavenger,'run'),(smart.upgrades,'run'),(smart.shop,'buy'),(smart.farming,'run')):
    stack.enter_context(patch.object(module,name,side_effect=AssertionError(f'{module.__name__}.{name} must be skipped')))
   _,result=smart.run(s,dict(steps=['quests','farming','shop'],prioritizeQuests=True,repeatQuestCombat=False,crystalLimit=300),lambda _:None)
  self.assertTrue(quest.called)
  self.assertTrue(quest.call_args.args[1]['prioritizeQuests'])
  self.assertFalse(quest.call_args.args[1]['autoResources'])
  self.assertFalse(quest.call_args.args[1]['repeatCombat'])
  self.assertEqual(combat.call_args.args[1]['maxBattles'],1)
  self.assertEqual(quest.call_args.args[1]['crystalLimit'],300)
  self.assertIsNone(result['error'])

 def test_quest_mod_work_is_included_with_a_selected_legend_without_resetting_budget(self):
  s=Session();s.profile['serverTime']=1;value=(s.profile,dict(results=[],crystalsSpent=0));goal=smart.legends.GOALS[0]['id']
  with ExitStack() as stack:
   for module,name in ((smart.questcombat,'run'),(smart.scavenger,'run'),(smart.upgrades,'run'),(smart.fleet,'quest_upgrades'),(smart.free_rewards,'claim_all_free'),(questcomplete,'run')):stack.enter_context(patch.object(module,name,return_value=value))
   stack.enter_context(patch.object(smart.objective_resources,'needs',return_value={}))
   farm=stack.enter_context(patch.object(smart.objective_resources,'farm',return_value=value))
   mods=stack.enter_context(patch.object(smart.modquests,'run',return_value=value))
   stack.enter_context(patch.object(smart.modquests,'credit_reserve',return_value=0))
   stack.enter_context(patch.object(smart.objectives,'overview',return_value=[]))
   stack.enter_context(patch.object(smart.legends,'priorities',return_value=(dict(name='Goal',requirements=[],unlocked=False,met=0,total=1),[])))
   _,result=smart.run(s,dict(steps=['quests'],legendGoal=goal,autoFarming=True,autoUpgrades=True,crystalLimit=300),lambda _:None)
  self.assertIsNone(result['error'],result)
  mods.assert_called_once();self.assertTrue(farm.call_args.kwargs['include_quests'])
  self.assertEqual(result['crystalLimit'],300);self.assertEqual(result['crystalsSpent'],0);self.assertIsNone(result['error'])
 def test_crystal_allowance_is_shared_by_conquest_farming_and_shop(self):
  session=Session();allowances=[]
  def conquest(s,payload,*args):
   allowances.append(('conquest',payload['crystalLimit']));s.profile['currencies'][0]['quantity']-=100
   return s.profile,dict(results=[],crystalsSpent=100)
  def farm(s,payload,*args):
   allowances.append(('farm',payload['crystalLimit']));s.profile['currencies'][0]['quantity']-=150
   return s.profile,dict(results=[],spent=150)
  def shop(s,payload,*args):
   allowances.append(('shop',payload['limits']['2']));s.profile['currencies'][0]['quantity']-=50
   return s.profile,dict(results=[],spent={2:50})
  with patch.object(smart.conquest,'smart_availability',return_value=dict(available=True)),patch.object(smart.conquest,'execute',side_effect=conquest),patch.object(smart.farming,'run',side_effect=farm),patch.object(smart.shop,'buy',side_effect=shop),patch.object(smart.free_rewards,'claim_all_free',return_value=(session.profile,dict(results=[],claimed=0))):
   _,r=smart.run(session,dict(autoResources=False,autoFarming=True,steps=['conquest','farming','shop'],farmNode='target',crystalLimit=300,shopLimits={'2':1000}),lambda _:None)
  self.assertEqual(allowances,[('conquest',150),('farm',200),('shop',50)]);self.assertEqual(r['crystalsSpent'],300);self.assertIsNone(r['error'])
 def test_owned_mod_quest_upgrades_run_with_farming_disabled_and_remaining_credit_budget(self):
  s=Session();s.profile.update(serverTime=1)
  s.profile['currencies'].append(dict(type=1,quantity=500000))
  value=(s.profile,dict(results=[],crystalsSpent=0))
  for prioritize in (False,True):
   with self.subTest(prioritize=prioritize),ExitStack() as stack:
    for module,name in ((smart.questcombat,'run'),(smart.fleet,'quest_upgrades'),(smart.free_rewards,'claim_all_free'),(questcomplete,'run')):
     stack.enter_context(patch.object(module,name,return_value=value))
    stack.enter_context(patch.object(smart.upgrades,'run',return_value=(s.profile,dict(results=[],creditsSpent=100000))))
    mods=stack.enter_context(patch.object(smart.modquests,'run',return_value=value))
    stack.enter_context(patch.object(smart.modquests,'credit_reserve',return_value=0))
    stack.enter_context(patch.object(smart.objectives,'overview',return_value=[]))
    stack.enter_context(patch.object(smart.objective_resources,'farm',side_effect=AssertionError('Farming disabled')))
    _,result=smart.run(s,dict(steps=['quests'],autoResources=False,autoFarming=False,autoUpgrades=True,upgradeCreditLimit=200000,prioritizeQuests=prioritize),lambda _:None)
   self.assertIsNone(result['error'],result)
   mods.assert_called_once();self.assertEqual(mods.call_args.args[1]['creditLimit'],100000)
 def test_daily_exception_retains_safe_cause_and_never_retries_or_runs_later_actions(self):
  s=Session();cause='Helper does not allow this method: BattleRpc.ResetWar'
  with patch.object(smart.activities,'run_challenge_dailies',side_effect=ValueError(cause)) as daily,patch.object(smart.events,'run_events') as later:
   _,result=smart.run(s,dict(steps=['dailies','events'],crystalLimit=0),lambda _:None)
  daily.assert_called_once();later.assert_not_called()
  self.assertIn(cause,result['error'])
  self.assertEqual(result['details']['Daily battles and Galactic War']['errorType'],'ValueError')
  self.assertEqual(result['crystalsSpent'],0)

 def test_unverified_stage_stops_later_actions(self):
  s=Session()
  with patch.object(smart.events,'run_events',return_value=(s.profile,dict(results=[dict(status='unverified')]),{})),patch.object(smart.conquest,'execute') as conquest:
   _,r=smart.run(s,dict(steps=['events','conquest'],crystalLimit=0),lambda _:None)
  conquest.assert_not_called();self.assertTrue(r['error'])

 def test_closed_conquest_is_skipped_and_does_not_stop_later_selected_steps(self):
  s=Session();availability=dict(available=False,reason='No active Conquest event is available; skipped until one opens')
  with patch.object(smart.conquest,'smart_availability',return_value=availability),patch.object(smart.conquest,'execute') as execute,patch.object(smart.events,'run_events',return_value=(s.profile,dict(results=[]),{})) as run_events:
   _,result=smart.run(s,dict(steps=['conquest','events'],crystalLimit=0),lambda _:None)
  execute.assert_not_called();run_events.assert_called_once()
  self.assertIsNone(result['error'])
  self.assertEqual(result['details']['Conquest']['results'][0]['status'],'skipped')
 def test_unconfirmed_free_claim_is_reconciled_once_then_low_level_campaigns_continue(self):
  s=Session();claim=(s.profile,dict(results=[],error='A request could not be confirmed. Processing stopped without retrying. Refresh the account before another batch.'))
  campaigns=(s.profile,dict(results=[dict(activity='C01L01',status='three stars')],error=None))
  with patch.object(smart.free_rewards,'claim_all_free',return_value=claim),patch.object(smart.campaigns,'run',return_value=campaigns) as missions:
   _,result=smart.run(s,dict(steps=['free','campaigns'],crystalLimit=0),lambda _:None)
  missions.assert_called_once()
  self.assertTrue(result['details']['Free rewards and inbox']['reconciledAfterUnknownClaim'])
  self.assertIsNone(result['error'])
  self.assertEqual(result['crystalsSpent'],0)

 def test_unconfirmed_claim_with_changed_account_does_not_continue_missions(self):
  s=Session();claim=(s.profile,dict(results=[],error='A request could not be confirmed. Processing stopped without retrying. Refresh the account before another batch.'))
  with patch.object(smart.free_rewards,'claim_all_free',return_value=claim),patch.object(smart.campaigns,'run') as missions:
   s.account=lambda:dict(s.profile,allyCode='622494918')
   _,result=smart.run(s,dict(steps=['free','campaigns'],crystalLimit=0),lambda _:None)
  missions.assert_not_called()
  self.assertTrue(result['error'])
 def test_defaults_do_not_spend_crystals_and_unsupported_raids_are_visible(self):
  s=Session()
  with patch.object(smart.guild,'claim_rewards',return_value=(s.profile,dict(results=[]))),patch.object(smart.free_rewards,'claim_all_free',return_value=(s.profile,dict(results=[]))):
   _,r=smart.run(s,dict(steps=['raids']),lambda _:None)
  self.assertEqual(r['crystalLimit'],0);self.assertTrue(any(x['status']=='manual review required' for x in r['results']))
 def test_invalid_spend_settings_fail_before_any_action(self):
  for payload in (dict(crystalLimit=True),dict(crystalLimit=-1),dict(shopLimits={'3':10}),dict(steps=['unknown'])):
   with self.assertRaises(ValueError):smart.run(None,payload,lambda _:None)

if __name__=='__main__':unittest.main()
