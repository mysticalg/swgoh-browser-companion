import sys,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questskills as quests
from protocol import field,decode,first,text

def catalogue():
 return dict(units={'A:ONE_STAR':dict(type=1,categories=['release_era_00_legacy'],skills=[dict(skillId='basic')],abilities=[dict(abilityId='attack',requiredSkillTier=-1)])},skills={'basic':dict(id='basic',abilityReference='attack',tier=[dict(recipeId='recipe'+str(n)) for n in range(3)])},abilities={'attack':dict(nameKey='Attack')},recipes={'recipe'+str(n):dict(type=6,requiredEraLevel=10*(n+1),ingredients=[dict(id='GRIND',type=3,minQuantity=10*(n+1),maxQuantity=10*(n+1)),dict(id='ability_A',type=7,minQuantity=n+1,maxQuantity=n+1)]) for n in range(3)})

class Session:
 def __init__(self,rank=2,advance=True,materials=100,credits=1000,wrong=None,material_id='ability_A'):
  self.rank=rank;self.tiers={};self.current=0;self.advance=advance;self.materials=materials;self.credits=credits;self.crystals=50;self.calls=[];self.wrong=wrong;self.material_id=material_id;self.update()
 def update(self):
  unit=field(1,'owned-A')+field(2,'A:ONE_STAR')+field(8,1)+field(9,1)+field(19,1)+b''.join(field(16,field(1,s)+field(2,t)) for s,t in self.tiers.items())
  self._initial={21:[field(1,'lesson')+field(2,self.current)+field(3,2)],5:[field(1,unit)+field(5,field(1,self.material_id)+field(2,self.materials))]}
 def account(self):return dict(level=10,serverTime=1,currencies=[dict(type=1,quantity=self.credits),dict(type=2,quantity=self.crystals)],roster=[])
 def rpc(self,service,method,payload):
  assert (service,method)==('UnitRpc','CraftSkill')
  p=decode(payload);assert text(p,1)=='owned-A';assert text(p,2)=='basic';assert 3 in p
  tier=first(p,3);self.calls.append(tier);self.credits-=10*(tier+1)+(self.wrong=='cost');self.materials-=0 if self.wrong=='materials' else tier+1
  self.crystals-=int(self.wrong=='crystals');self.tiers['basic']=tier if self.wrong!='tier' else tier+1
  if tier==self.rank-2 and self.advance:self.current+=1
  self.update();return {}

class SkillQuestTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.data=catalogue();self.stack.enter_context(patch.object(quests,'DATA',self.data))
  self.row=dict(id='lesson',description='Upgrade 2 Abilities to level 2',current=0,target=2,claimed=False,ready=False)
  def overview(initial,*a,**k):return [dict(self.row,current=first(decode(initial[21][0]),2))]
  self.stack.enter_context(patch.object(quests.objectives,'overview',side_effect=overview))
 def run_quest(self,s,limit=1000):return quests.run(s,dict(creditLimit=limit),lambda _:None)[1]
 def test_native_absent_skill_rank_one_first_upgrade_sends_tier_zero(self):
  s=Session();r=self.run_quest(s)
  self.assertIsNone(r['error']);self.assertEqual(s.calls,[0]);self.assertEqual((s.tiers['basic'],s.current,r['creditsSpent'],r['crystalsSpent']),(0,1,10,0))
 def test_rank_four_plans_and_executes_exact_three_step_chain_then_checks_counter(self):
  self.row['description']='Upgrade 4 Abilities to level 4';s=Session(rank=4);r=self.run_quest(s)
  self.assertEqual(s.calls,[0,1,2]);self.assertEqual((s.current,r['abilitiesUpgraded'],r['creditsSpent'],s.materials),(1,1,60,94));self.assertEqual(r['results'][0]['status'],'progress verified')
 def test_material_lesson_uses_the_exact_native_material_debit(self):
  self.row['description']='Use 1 Mk I ability materials';self.row['target']=1;self.data['recipes']['recipe0']['ingredients'][1]['id']='ability_mat_A';s=Session(material_id='ability_mat_A');r=self.run_quest(s)
  self.assertEqual(s.calls,[0]);self.assertEqual((s.current,r['abilitiesUpgraded'],r['creditsSpent'],s.materials),(1,1,10,99));self.assertEqual(r['results'][0]['status'],'progress verified')
 def test_material_target_includes_every_skipped_rank_in_one_native_bulk_upgrade(self):
  self.row.update(description='Use 3 Mk III ability materials',target=1)
  for index in (0,1):self.data['recipes']['recipe'+str(index)]['ingredients'][1]['id']='ability_mat_A'
  self.data['recipes']['recipe2']['ingredients'][1]['id']='ability_mat_C'
  class BulkSession(Session):
   def __init__(self):
    self.pools={'ability_mat_A':10,'ability_mat_C':10};super().__init__(rank=4)
   def update(self):
    super().update();inventory=decode(self._initial[5][0]);inventory[5]=[field(1,key)+field(2,value) for key,value in self.pools.items()]
    self._initial[5]=[b''.join(field(tag,value) for tag,values in inventory.items() for value in values)]
   def rpc(self,service,method,payload):
    self.calls.append(first(decode(payload),3));self.credits-=60
    self.pools['ability_mat_A']-=3;self.pools['ability_mat_C']-=3
    self.tiers['basic']=2;self.current=1;self.update();return {}
  session=BulkSession();result=self.run_quest(session)
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls,[2])
  self.assertEqual(result['creditsSpent'],60);self.assertEqual(session.pools,{'ability_mat_A':7,'ability_mat_C':7})
  for shortage in ('credits','materials','gate','zeta'):
   session=BulkSession()
   if shortage=='materials':session.pools['ability_mat_A']=2;session.update()
   with patch.dict(self.data['skills']['basic']['tier'][0],{'requiredUnitLevel':99} if shortage=='gate' else {'isZetaTier':True} if shortage=='zeta' else {}):
    result=self.run_quest(session,59 if shortage=='credits' else 1000)
   self.assertEqual(session.calls,[],shortage)
 def test_existing_native_tier_zero_is_rank_two_not_rank_one(self):
  self.row['description']='Upgrade 3 Abilities to level 3';s=Session(rank=3);s.tiers['basic']=0;s.update();r=self.run_quest(s)
  self.assertEqual(s.calls,[1]);self.assertEqual((s.current,r['creditsSpent']),(1,20))
 def test_does_not_repeat_already_sufficient_rank_or_spend_to_max_it(self):
  s=Session();s.tiers['basic']=0;s.update();r=self.run_quest(s)
  self.assertEqual(s.calls,[]);self.assertEqual(r['abilitiesUpgraded'],0)
 def test_entire_remaining_chain_must_fit_owned_materials_and_credit_limit(self):
  self.row['description']='Upgrade 4 Abilities to level 4'
  for mats,limit in [(5,1000),(100,59),(0,1000),(100,0)]:
   s=Session(rank=4,materials=mats);r=self.run_quest(s,limit);self.assertEqual(s.calls,[])
 def test_native_legacy_path_uses_unit_level_gates_not_recipe_era_level(self):
  s=Session();self.assertIsNotNone(quests.quote(s._initial,s.account(),2,1000))
  self.data['skills']['basic']['tier'][0]['requiredUnitLevel']=2
  self.assertIsNone(quests.quote(s._initial,s.account(),2,1000))
 def test_era_ships_recipe_gates_and_unsupported_materials_are_not_spent(self):
  mutations=[lambda d:d['units']['A:ONE_STAR'].update(categories=['release_era_01']),lambda d:d['units']['A:ONE_STAR'].update(type=2),lambda d:d['recipes']['recipe0'].update(craftRequirement={'id':'unknown'}),lambda d:d['recipes']['recipe0']['ingredients'][0].update(id='PREMIUM'),lambda d:d['recipes']['recipe0']['ingredients'][1].update(maxQuantity=2),lambda d:d['skills']['basic']['tier'][0].update(isZetaTier=True),lambda d:d['skills']['basic']['tier'][0].update(isOmicronTier=True),lambda d:d['units']['A:ONE_STAR']['skills'][0].update(requiredTier=2),lambda d:d['units']['A:ONE_STAR']['abilities'][0].update(requiredRarity=2),lambda d:d['units']['A:ONE_STAR']['abilities'][0].update(requiredSkillTier=0),lambda d:d['units']['A:ONE_STAR']['abilities'][0].update(unlockRecipeId='purchase')]
  for mutate in mutations:
   d=catalogue();mutate(d);s=Session()
   with self.subTest(data=d),patch.object(quests,'DATA',d):r=self.run_quest(s)
   self.assertEqual(s.calls,[])
 def test_counter_stall_pauses_later_passes_for_same_quest_state(self):
  s=Session(advance=False);r=self.run_quest(s)
  self.assertIn('counter did not increase',r['results'][0]['reason'])
  s.tiers={};s.update();self.run_quest(s)
  self.assertEqual(s.calls,[0]);self.assertIn(('lesson',0),s._quest_skills_paused)
 def test_wrong_cost_material_rank_or_crystal_change_stops_without_retrying(self):
  self.row['description']='Upgrade 4 Abilities to level 4'
  for wrong in ('cost','materials','tier','crystals'):
   s=Session(rank=4,wrong=wrong);r=self.run_quest(s)
   self.assertEqual(s.calls,[0]);self.assertIn('did not match',r['error']);self.assertEqual(r['crystalsSpent'],int(wrong=='crystals'))
 def test_uncertain_write_is_never_retried(self):
  s=Session()
  with patch.object(s,'rpc',side_effect=TimeoutError) as rpc:r=self.run_quest(s)
  self.assertEqual(rpc.call_count,1);self.assertIn('could not be confirmed',r['error'])
 def test_scoped_preparation_verifies_each_native_rank_and_debit(self):
  s=Session(rank=4);row=quests.quote(s._initial,s.account(),4,1000,base_filter='A',skill_filter='basic')
  _,result=quests.craft_quote(s,s.account(),dict(row,featId='blind',nodeId='node'))
  self.assertIsNone(result['error']);self.assertEqual(s.calls,[0,1,2]);self.assertEqual(result['creditsSpent'],60);self.assertEqual(result['crystalsSpent'],0)
  self.assertIsNone(quests.quote(Session()._initial,s.account(),2,1000,base_filter='other'))
  self.assertIsNone(quests.quote(Session()._initial,s.account(),2,1000,skill_filter='other'))
 def test_scoped_preparation_changed_quote_or_uncertain_result_never_retries(self):
  s=Session(rank=4);row=quests.quote(s._initial,s.account(),4,1000);s.materials=0;s.update()
  _,result=quests.craft_quote(s,s.account(),row);self.assertEqual(s.calls,[]);self.assertIn('quote changed',result['error'])
  for wrong in ('cost','materials','tier','crystals'):
   s=Session(rank=4,wrong=wrong);row=quests.quote(s._initial,s.account(),4,1000)
   _,result=quests.craft_quote(s,s.account(),row)
   self.assertEqual(s.calls,[0]);self.assertTrue(result['spendingUncertain']);self.assertTrue(result['reconciliationNeeded']);self.assertEqual(result['crystalsSpent'],int(wrong=='crystals'))
  s=Session(rank=4);row=quests.quote(s._initial,s.account(),4,1000)
  with patch.object(s,'rpc',side_effect=TimeoutError) as rpc:_,result=quests.craft_quote(s,s.account(),row)
  self.assertEqual(rpc.call_count,1);self.assertTrue(result['spendingUncertain'])
 def test_cancellation_between_rank_steps_stops_next_rpc(self):
  self.row['description']='Upgrade 4 Abilities to level 4';s=Session(rank=4);original=s.rpc
  def upgrade(*args):
   result=original(*args)
   if s.calls==[0]:raise quests.job_control.JobCancelled('cancelled')
   return result
  with patch.object(s,'rpc',side_effect=upgrade),self.assertRaises(quests.job_control.JobCancelled):self.run_quest(s)
  self.assertEqual(s.calls,[0])
 def test_claimed_ready_and_locked_lessons_skip_upgrades(self):
  for flag,value in [('claimed',True),('ready',True),('passGated',True),('claimBlocked','locked'),('shardRequirements',[{}])]:
   self.row[flag]=value;s=Session();self.run_quest(s);self.assertEqual(s.calls,[]);self.row.pop(flag)
 def test_invalid_options_reject_before_account_access(self):
  for payload in [dict(creditLimit=True),dict(creditLimit=-1),dict(maxAbilities=0),dict(crystalLimit=5)]:
   with self.assertRaises(ValueError):quests.run(None,payload,lambda _:None)
 def test_complete_all_upgrades_skills_without_enabling_farming(self):
  import questcomplete as complete
  for enabled in (False,True):
   s=Session();empty=lambda *a,**k:(s.account(),dict(results=[]))
   with ExitStack() as stack:
    for module,name in ((complete.objectives,'run'),(complete.questlevels,'run'),(complete.questmissions,'run'),(complete.questcombat,'run'),(complete.smart,'run'),(complete.upgrades,'run'),(complete.modquests,'run'),(complete.fleet,'quest_upgrades'),(complete.questcollection,'run')):stack.enter_context(patch.object(module,name,side_effect=empty))
    stack.enter_context(patch.object(complete.objective_resources,'farm',side_effect=AssertionError('No farming')));stack.enter_context(patch.object(complete.shop,'buy',side_effect=AssertionError('No shipments')))
    _,r=complete.run(s,dict(maxPasses=1,autoUpgrades=enabled,autoFarming=False,autoResources=False,creditLimit=100,crystalLimit=0),lambda _:None)
   self.assertIsNone(r['error'],r);self.assertEqual(s.calls,[0] if enabled else []);self.assertEqual(r['crystalsSpent'],0)

class RealSkillMetadataTests(unittest.TestCase):
 def test_actual_native_lesson_definitions_and_cal_recipe_mapping(self):
  data=quests.DATA;skill=data['skills']['basicskill_CALKESTIS']
  self.assertEqual(skill['tier'][0]['recipeId'],'SKILLRECIPE_BASIC_T1')
  self.assertEqual(skill['tier'][2]['recipeId'],'SKILLRECIPE_BASIC_T3')
  self.assertEqual(data['recipes']['SKILLRECIPE_BASIC_T1']['ingredients'][0]['minQuantity'],700)
  unit=data['units']['CALKESTIS:SEVEN_STAR'];self.assertIn('release_era_00_legacy',unit['categories'])
  self.assertEqual(next(r for r in unit['abilities'] if r['abilityId']==skill['abilityReference'])['requiredSkillTier'],-1)
  lessons=[]
  for q in quests.objectives.DATA.values():
   for task in q.get('task',[]):
    description=quests.localize(task['descKey'])
    if quests.LESSON.fullmatch(description):lessons.append(description)
  self.assertEqual(set(lessons),{'Upgrade 2 Abilities to level 2','Upgrade 3 Abilities to level 3','Upgrade 4 Abilities to level 4'})

if __name__=='__main__':unittest.main()
