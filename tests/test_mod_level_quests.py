import sys,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questmodlevels as ml
from protocol import field,decode,first,text
QUEST=dict(id='upgrade',description='Upgrade 30 Mods',current=0,target=30,claimed=False,ready=False,tasks=[])

class Session:
 def __init__(self,wrong=None):self.xp=0;self.credits=1000000;self.count=29;self.calls=[];self.wrong=wrong;self.update()
 def update(self):
  stat=field(3,5)+field(6,5*10**8)
  mod=field(1,'owned')+field(2,'151')+field(4,max(int(k)+1 for k,v in ml.DATA['tables']['statmodlevelexperience_FIVE_STAR_DEFAULT'].items() if v<=self.xp))+field(5,1)+field(14,self.xp)+field(15,field(1,1)+field(2,1150))+field(12,field(2,stat))
  self._initial={5:[field(13,mod)]}
 def account(self):return dict(serverTime=1,currencies=[dict(type=1,quantity=self.credits),dict(type=2,quantity=50)],level=85)
 def rpc(self,service,method,payload):
  p=decode(payload);assert (service,method)==('StatModRpc','LevelMod');assert text(p,1)=='owned';assert 1<=first(p,4)<=216;assert text(p,3);assert 2 not in p
  self.calls.append(payload);old_level=max(int(k)+1 for k,v in ml.DATA['tables']['statmodlevelexperience_FIVE_STAR_DEFAULT'].items() if v<=self.xp);self.xp=min(486000,self.xp+2250*first(p,4)-(1 if self.wrong=='xp' else 0));self.credits-=1150*first(p,4)+(1 if self.wrong=='cost' else 0)
  new_level=max(int(k)+1 for k,v in ml.DATA['tables']['statmodlevelexperience_FIVE_STAR_DEFAULT'].items() if v<=self.xp)
  if self.wrong!='counter':self.count+=new_level-old_level
  self.update();return {}

class PromotionSession(Session):
 def __init__(self,materials=True,owner_gear=None):self.materials=materials;self.owner_gear=owner_gear;super().__init__()
 def update(self):
  super().update();inventory=decode(first(self._initial,5));mod=decode(first(inventory,13));mod[5]=[5]
  raw=b''.join(field(k,v) for k,values in mod.items() for v in values)
  if self.owner_gear is None:result=field(13,raw)
  else:result=field(1,field(1,'owner')+field(19,self.owner_gear)+field(21,raw))
  if self.materials:
   for item in ml.modquests.PROMOTIONS['151']['recipe']['ingredients']:
    if item['type']==7:result+=field(5,field(1,item['id'])+field(2,item['minQuantity']))
  self._initial[5]=[result]

PROMOTION=dict(id='promote',description='Slice a Rarity 5 Tier A mod to Rarity 6 Tier E',current=0,target=1,claimed=False,ready=False,tasks=[])
SLICE=dict(id='slice',description='Slice a Rarity 5 Tier C mod to Tier B',current=0,target=1,claimed=False,ready=False,tasks=[])

class SliceSession(Session):
 def __init__(self,materials=True,tier=3):
  self.slice_count=0;self.tier=tier;self.materials={c['id']:c['minQuantity'] if materials else 0 for c in ml.modquests.DATA['151']['tiers']['3']['ingredients'] if c['type']==7};super().__init__()
 def update(self):
  super().update();inventory=decode(first(self._initial,5));mod=decode(first(inventory,13));mod[5]=[self.tier]
  raw=b''.join(field(k,v) for k,values in mod.items() for v in values)
  self._initial[5]=[field(13,raw)+b''.join(field(5,field(1,id)+field(2,q)) for id,q in self.materials.items())]
 def rpc(self,service,method,payload):
  if method!='TierMod':return super().rpc(service,method,payload)
  assert service=='StatModRpc' and text(decode(payload),1)=='owned'
  self.calls.append(payload);self.credits-=63000;self.tier+=1;self.slice_count+=1
  for id in self.materials:self.materials[id]=0
  self.update();return {}

class ModLevelTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close);self.stack.enter_context(patch.object(ml,'runtime_config',return_value={5:2250,6:5000}))
 def quests(self,s):return patch.object(ml.objectives,'overview',side_effect=lambda *_:[dict(QUEST,current=s.count,ready=s.count>=30)])
 def test_batched_native_xp_and_exact_cost_advance_the_displayed_level_and_counter(self):
  s=Session()
  with self.quests(s):_,r=ml.run(s,dict(creditLimit=3450),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(len(s.calls),1);self.assertEqual(r['results'][0]['current'],30);self.assertEqual(r['creditsSpent'],3450);self.assertEqual(r['results'][0]['level'],2)
 def test_wrong_xp_cost_or_counter_stops_after_one_write(self):
  for wrong in ('xp','cost','counter'):
   s=Session(wrong)
   with self.quests(s):_,r=ml.run(s,dict(creditLimit=5000,maxUpgrades=10),lambda _:None)
   self.assertIn('did not match',r['error']);self.assertEqual(len(s.calls),1)
 def test_failed_counter_is_not_retried_on_the_same_saved_state(self):
  s=Session('counter')
  with self.quests(s):
   ml.run(s,dict(creditLimit=5000),lambda _:None);ml.run(s,dict(creditLimit=5000),lambda _:None)
  self.assertEqual(len(s.calls),1)
 def test_no_quest_or_insufficient_credits_never_spends(self):
  for budget in (0,1149):
   s=Session()
   with self.quests(s):_,r=ml.run(s,dict(creditLimit=budget),lambda _:None)
   self.assertEqual(s.calls,[])
  s=Session()
  with patch.object(ml.objectives,'overview',return_value=[]):ml.run(s,dict(creditLimit=5000),lambda _:None)
  self.assertEqual(s.calls,[])
 def test_standalone_owned_mod_enhancement_has_an_explicit_bound(self):
  s=Session()
  with patch.object(ml.objectives,'overview',return_value=[]):_,r=ml.run(s,dict(questOnly=False,creditLimit=1150,maxUpgrades=1),lambda _:None)
  self.assertEqual(len(s.calls),1);self.assertIsNone(r['error'])
 def test_full_upgrade_batches_all_native_xp_increments_in_one_request(self):
  s=Session()
  with patch.object(ml.objectives,'overview',return_value=[]):_,r=ml.run(s,dict(questOnly=False,creditLimit=1000000,maxUpgrades=1),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(len(s.calls),1)
  self.assertEqual((first(decode(s.calls[0]),4),r['creditsSpent'],r['results'][0]['level']),(216,248400,15))
 def test_native_descriptions_and_nested_counts(self):
  for desc in ('Upgrade 30 Mods','Upgrade a Mod 10 times','Level up Mods 50 times'):
   parent=dict(QUEST,description=desc,tasks=[dict(id='child',description=desc,current=2,target=50,claimed=False)])
   with patch.object(ml.objectives,'overview',return_value=[parent]):rows=ml.plans({},dict(serverTime=1))
   self.assertEqual(len(rows),1);self.assertEqual(rows[0]['id'],'child')
 def test_invalid_options_do_not_access_account(self):
  for p in (dict(creditLimit=True),dict(maxUpgrades=0),dict(questOnly='yes'),dict(crystalLimit=10)):
   with self.assertRaises(ValueError):ml.run(None,p,lambda _:None)
 def test_partial_xp_is_preparation_not_a_completed_quest(self):
  s=Session()
  with self.quests(s):_,r=ml.run(s,dict(creditLimit=1150),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual((s.xp,s.count,r['creditsSpent']),(2250,29,1150))
  self.assertEqual(r['results'][0]['status'],'XP preparation verified')
 def test_low_level_and_zero_allowance_do_not_fetch_game_configuration(self):
  for level,budget in ((49,10000),(85,0)):
   s=Session();p=s.account();p['level']=level
   with patch.object(s,'account',return_value=p),self.quests(s),patch.object(ml,'runtime_config') as config:
    _,r=ml.run(s,dict(creditLimit=budget),lambda _:None)
   config.assert_not_called();self.assertEqual(s.calls,[]);self.assertEqual(r['creditsSpent'],0)
 def test_six_dot_quest_preparation_reserves_the_whole_promotion_recipe(self):
  s=PromotionSession()
  with patch.object(ml.objectives,'overview',return_value=[PROMOTION]):_,r=ml.run(s,dict(creditLimit=448400),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual((len(s.calls),r['creditsSpent']),(1,248400))
  row=r['results'][0];self.assertEqual((row['level'],row['current'],row['status']),(15,0,'prerequisite verified'))
 def test_missing_recipe_or_one_credit_short_never_prepares_a_promotion(self):
  for session,budget in ((PromotionSession(materials=False),448400),(PromotionSession(),448399),(PromotionSession(owner_gear=11),448400)):
   with patch.object(ml.objectives,'overview',return_value=[PROMOTION]):_,r=ml.run(session,dict(creditLimit=budget),lambda _:None)
   self.assertEqual((session.calls,r['creditsSpent']),([],0))
 def test_gear_twelve_equipped_mod_can_be_prepared_without_removing_it(self):
  s=PromotionSession(owner_gear=12)
  with patch.object(ml.objectives,'overview',return_value=[PROMOTION]):_,r=ml.run(s,dict(creditLimit=448400),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(len(s.calls),1)
  self.assertEqual(ml.modmanage.inventory(s._initial)['owned'][1],'owner')
 def test_ordinary_slice_levels_owned_mod_then_uses_reserved_recipe_and_counter(self):
  s=SliceSession()
  with patch.object(ml.objectives,'overview',side_effect=lambda *_:[dict(SLICE,current=s.slice_count,ready=s.slice_count>=1)]):
   _,prepared=ml.run(s,dict(creditLimit=311400),lambda _:None)
   self.assertIsNone(prepared['error'],prepared);self.assertEqual(prepared['creditsSpent'],248400)
   self.assertEqual(prepared['results'][0]['status'],'prerequisite verified');self.assertEqual(s.slice_count,0)
   _,sliced=ml.modquests.run(s,dict(creditLimit=311400-prepared['creditsSpent']),lambda _:None)
  self.assertIsNone(sliced['error'],sliced);self.assertEqual((s.tier,s.slice_count,sliced['creditsSpent']),(4,1,63000))
  self.assertEqual(len(s.calls),2);self.assertEqual(sliced['crystalsSpent'],0)
 def test_ordinary_slice_never_prepares_wrong_tier_missing_materials_or_one_credit_short(self):
  for s,budget in ((SliceSession(),311399),(SliceSession(materials=False),311400),(SliceSession(tier=2),311400)):
   with patch.object(ml.objectives,'overview',return_value=[SLICE]):_,r=ml.run(s,dict(creditLimit=budget),lambda _:None)
   self.assertEqual(s.calls,[]);self.assertEqual(r['creditsSpent'],0)
 def test_slice_rejects_an_unquoted_material_debit_even_when_its_counter_advances(self):
  s=SliceSession();s.xp=486000;s.materials['unrelated-material']=10;s.update()
  with patch.object(ml.objectives,'overview',side_effect=lambda *_:[dict(SLICE,current=s.slice_count,ready=s.slice_count>=1)]):
   _,r=ml.modquests.run(s,dict(creditLimit=63000),lambda _:None)
  self.assertTrue(r['error']);self.assertEqual(s.slice_count,1);self.assertEqual(len(s.calls),1)
  self.assertEqual(r['results'][0]['status'],'unverified')
 def test_slice_preparation_preview_shows_full_credit_reserve_without_leveling(self):
  s=SliceSession()
  with patch.object(ml.objectives,'overview',return_value=[SLICE]):_,r=ml.run(s,dict(creditLimit=311400,previewOnly=True),lambda _:None)
  self.assertEqual(s.calls,[]);self.assertEqual(r['creditsSpent'],0);self.assertTrue(r['previewOnly'])
  self.assertEqual((r['results'][0]['creditsRequired'],r['results'][0]['sliceCreditsReserved']),(248400,63000))

class RuntimeConfigTests(unittest.TestCase):
 def session(self):
  class Metadata:
   def __init__(self):self.calls=0;self._initial={};self.version=ml.DATA['version'];self.config={k:str(v) for k,v in zip(ml.XP_KEYS.values(),(375,750,1250,1750,2250,5000,7500))}
   def rpc(self,service,method,payload):
    self.calls+=1;assert (service,method)==('ContentRpc','GetMetadata');assert first(decode(payload),2)==1
    return {1:[field(1,k)+field(2,v) for k,v in self.config.items()],10:[self.version.encode()]}
  return Metadata()
 def test_runtime_values_are_cached_and_account_overrides_are_reapplied(self):
  s=self.session()
  with patch.object(ml.time,'monotonic',return_value=10):self.assertEqual(ml.runtime_config(s)[5],2250)
  s._initial={4:[field(1,ml.XP_KEYS[5])+field(2,'2500')]}
  with patch.object(ml.time,'monotonic',return_value=100):self.assertEqual(ml.runtime_config(s)[5],2500)
  self.assertEqual(s.calls,1)
  with patch.object(ml.time,'monotonic',return_value=3610):ml.runtime_config(s)
  self.assertEqual(s.calls,2)
 def test_missing_invalid_or_mismatched_game_data_refuses_cost_assumptions(self):
  for change in ('missing','invalid','version'):
   s=self.session()
   if change=='missing':s.config.pop(ml.XP_KEYS[5])
   elif change=='invalid':s.config[ml.XP_KEYS[5]]='0'
   else:s.version='different game tables'
   with self.assertRaises(ValueError):ml.runtime_config(s)

class UpgradeIntegrationTests(unittest.TestCase):
 def test_smart_mod_levels_follow_upgrade_toggle_and_leave_slice_credit_reserve(self):
  import smart,questcomplete
  for enabled in (True,False):
   s=Session();p=s.account();p.update(allyCode='123456789',roster=[],dailies=[]);s.account=lambda:p;empty=(p,dict(results=[]))
   with self.subTest(enabled=enabled),ExitStack() as stack:
    for module,name in ((smart.questcombat,'run'),(smart.free_rewards,'claim_all_free'),(smart.fleet,'quest_upgrades'),(questcomplete,'run')):stack.enter_context(patch.object(module,name,return_value=empty))
    for module,amount in ((smart.upgrades,50),(smart.questskills,30),(smart.questgear,20),(smart.questcollection,100)):
     stack.enter_context(patch.object(module,'run',return_value=(p,dict(results=[],creditsSpent=amount))))
    stack.enter_context(patch.object(smart.modquests,'credit_reserve',return_value=20))
    stack.enter_context(patch.object(smart.objectives,'overview',return_value=[]))
    stack.enter_context(patch.object(smart.objective_resources,'farm',side_effect=AssertionError('Farming is disabled')))
    enhance=stack.enter_context(patch.object(smart.questmodlevels,'run',return_value=(p,dict(results=[],creditsSpent=60))))
    slicing=stack.enter_context(patch.object(smart.modquests,'run',return_value=empty))
    _,r=smart.run(s,dict(steps=['quests'],prioritizeQuests=True,autoUpgrades=enabled,autoResources=False,autoFarming=False,upgradeCreditLimit=500),lambda _:None)
   self.assertIsNone(r['error'],r)
   if enabled:
    self.assertEqual(enhance.call_args.args[1],dict(creditLimit=280));self.assertFalse(enhance.call_args.kwargs['enrich_result'])
    self.assertEqual(slicing.call_args.args[1],dict(creditLimit=240))
   else:enhance.assert_not_called();slicing.assert_not_called()
 def test_complete_all_uses_remaining_credits_without_enabling_farming(self):
  import questcomplete as complete
  for enabled in (True,False):
   s=Session();p=s.account();p.update(allyCode='123456789',roster=[],dailies=[]);s.account=lambda:p;empty=(p,dict(results=[]))
   with self.subTest(enabled=enabled),ExitStack() as stack:
    for module,name in ((complete.objectives,'run'),(complete.questlevels,'run'),(complete.questmissions,'run'),(complete.questcombat,'run'),(complete.smart,'run'),(complete.lightspeed,'run'),(complete.fleet,'quest_upgrades'),(complete.questcollection,'run')):stack.enter_context(patch.object(module,name,return_value=empty))
    stack.enter_context(patch.object(complete.objectives,'overview',return_value=[]));stack.enter_context(patch.object(complete.objectives,'unlock_targets',return_value=set()))
    stack.enter_context(patch.object(complete.unlocks,'unlock_quote',return_value=dict(units=[])))
    for module,amount in ((complete.upgrades,50),(complete.questskills,30),(complete.questgear,20)):
     stack.enter_context(patch.object(module,'run',return_value=(p,dict(results=[],creditsSpent=amount))))
    stack.enter_context(patch.object(complete.modquests,'credit_reserve',return_value=20))
    stack.enter_context(patch.object(complete.objective_resources,'farm',side_effect=AssertionError('Farming is disabled')))
    enhance=stack.enter_context(patch.object(complete.questmodlevels,'run',return_value=(p,dict(results=[],creditsSpent=60))))
    slicing=stack.enter_context(patch.object(complete.modquests,'run',return_value=empty))
    _,r=complete.run(s,dict(autoResources=False,autoUpgrades=enabled,autoFarming=False,creditLimit=300,maxPasses=1),lambda _:None)
   self.assertIsNone(r['error'],r)
   if enabled:
    self.assertEqual(enhance.call_args.args[1],dict(creditLimit=180));self.assertEqual(slicing.call_args.args[1],dict(creditLimit=140))
   else:enhance.assert_not_called();slicing.assert_not_called()

if __name__=='__main__':unittest.main()
