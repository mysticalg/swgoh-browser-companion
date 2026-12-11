import sys,unittest
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questgear as quests
from protocol import field,decode,first,text

class Session:
 def __init__(self,description='Equip Gear once',target=1,gear=6,parts=0,advance=True,wrong=False,partial=False):
  self.description=description;self.target=target;self.current=0;self.gear=gear;self.parts=parts;self.tier=1;self.slots={};self.credits=100;self.calls=[];self.advance=advance;self.wrong=wrong;self.partial=partial;self.update()
 def update(self):
  u=field(1,'owned')+field(2,'A:ONE_STAR')+field(8,1)+field(9,1)+field(19,self.tier)+b''.join(field(18,field(1,id)+field(2,slot)) for slot,id in self.slots.items())
  self._initial={5:[field(1,u)+field(10,field(1,'gear')+field(2,self.gear))+field(10,field(1,'part')+field(2,self.parts))],21:[field(1,'lesson')+field(2,self.current)+field(3,self.target)]}
 def account(self):return dict(serverTime=1,level=85,currencies=[dict(type=1,quantity=self.credits),dict(type=2,quantity=50)],roster=[dict(definition='A',level=1,stars=1,gear=self.tier,relic=0)])
 def rpc(self,service,method,payload):
  p=decode(payload);self.calls.append(method)
  if method=='Craft':self.parts-=2;self.gear+=1;self.credits-=10
  elif method=='SlotEquipment':
   for raw in p[2][:1] if self.partial else p[2]:
    slot=decode(raw);self.slots[first(slot,2)]=text(slot,1);self.gear-=1
    if self.advance and not self.description.startswith(('Upgrade','Get ')):self.current+=1
  elif method=='TierUpUnit':
   assert len(self.slots)==6;self.tier=first(p,2);self.slots={}
   if self.advance and (not self.description.startswith('Get ') or self.tier>=3):self.current+=1
  else:raise AssertionError(method)
  if self.wrong:self.credits-=1
  self.update();return {}

class GearActionQuestTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.data=dict(units={'A':{'1':['gear']*6}},equipment={'gear':dict(level=1,rarity=1)})
  self.stack.enter_context(patch.object(quests.upgrades,'DATA',self.data))
  self.stack.enter_context(patch.object(quests,'UNITS',{'A':dict(type=1,name='Character A')}))
  self.stack.enter_context(patch.dict(quests.traincraft.DATA,dict(gearRecipes={'gear':'recipe'},recipes={'recipe':dict(id='recipe',ingredients=[dict(id='part',type=11,minQuantity=2,maxQuantity=2),dict(id='GRIND',type=3,minQuantity=10,maxQuantity=10)],result=dict(minQuantity=1,maxQuantity=1))})))
 def run_quest(self,s,limit=100,maximum=100):
  def overview(*args,**kwargs):return [dict(id='lesson',description=s.description,current=s.current,target=s.target,claimed=False,ready=s.current>=s.target)]
  with patch.object(quests.objectives,'overview',side_effect=overview):return quests.run(s,dict(creditLimit=limit,maxActions=maximum),lambda _:None)[1]
 def test_equip_once_stops_after_one_verified_slot_without_tiering(self):
  s=Session();r=self.run_quest(s)
  self.assertIsNone(r['error']);self.assertEqual(s.calls,['SlotEquipment']);self.assertEqual(s.current,1);self.assertEqual(len(s.slots),1)
 def test_counted_daily_fills_only_remaining_required_slots(self):
  s=Session(description='Fill 3 Character Gear slot(s)',target=3);s.current=1;s.update();r=self.run_quest(s)
  self.assertIsNone(r['error']);self.assertEqual(s.calls,['SlotEquipment']*2);self.assertEqual(s.current,3)
 def test_tier_lesson_checks_counter_at_tier_up_after_six_slots(self):
  s=Session(description="Upgrade a character's gear level 1 time.");r=self.run_quest(s)
  self.assertIsNone(r['error']);self.assertEqual(s.calls,['SlotEquipment','TierUpUnit']);self.assertEqual((s.tier,s.current),(2,1))
 def test_owned_component_crafting_precedes_verified_tier_upgrade_without_energy(self):
  s=Session(description="Upgrade a character's gear level 1 time.",gear=0,parts=12);r=self.run_quest(s,60)
  self.assertIsNone(r['error']);self.assertEqual((s.current,s.tier,s.parts,r['creditsSpent']),(1,2,0,60));self.assertEqual(s.calls.count('Craft'),6)
 def test_one_slot_can_craft_without_having_components_for_the_whole_tier(self):
  s=Session(gear=0,parts=2);r=self.run_quest(s,10)
  self.assertIsNone(r['error']);self.assertEqual(s.calls,['Craft','SlotEquipment']);self.assertEqual(s.current,1)
 def test_tier_requires_entire_remaining_chain_before_spending(self):
  for parts,limit in [(10,100),(12,59)]:
   s=Session(description="Upgrade a character's gear level 1 time.",gear=0,parts=parts);r=self.run_quest(s,limit)
   self.assertEqual(s.calls,[]);self.assertIsNone(r['error'])
 def test_unit_level_and_rarity_gates_prevent_partial_tier_preparation(self):
  for gate,value in [('level',2),('rarity',2)]:
   with patch.dict(self.data['equipment']['gear'],{gate:value}):
    s=Session(description="Upgrade a character's gear level 1 time.");r=self.run_quest(s);self.assertEqual(s.calls,[])
 def test_stalled_counter_or_wrong_cost_stops_after_first_write(self):
  for options in [dict(advance=False),dict(wrong=True)]:
   s=Session(**options);r=self.run_quest(s);self.assertEqual(s.calls,['SlotEquipment']);self.assertTrue(r['error'])
 def test_existing_full_slots_need_only_tier_up(self):
  s=Session(description="Upgrade a character's gear level 1 time.",gear=0);s.slots={i:'gear' for i in range(6)};s.update();r=self.run_quest(s,0)
  self.assertIsNone(r['error']);self.assertEqual(s.calls,['TierUpUnit']);self.assertEqual(s.current,1)
 def investment(self,s,maximum=100):
  self.data['units']['A']['2']=['gear']*6
  with patch.object(quests.objectives,'upgrade_targets',side_effect=lambda *a,**k:[dict(base='A',name='Character A',kind='gear',target=3)] if s.tier<3 else []):
   return self.run_quest(s,maximum=maximum)
 def test_investment_counts_only_the_final_tier_and_stops_at_its_target(self):
  s=Session(description='Get 1 Character to Gear tier III',gear=12);r=self.investment(s)
  self.assertIsNone(r['error']);self.assertEqual((s.tier,s.current),(3,1));self.assertEqual(len(s.calls),4)
  self.assertEqual(s.calls.count('TierUpUnit'),2)
 def test_intermediate_tier_does_not_require_a_roster_counter_increment(self):
  s=Session(description='Get 1 Character to Gear tier III',gear=12);r=self.investment(s,maximum=2)
  self.assertIsNone(r['error']);self.assertEqual((s.tier,s.current),(2,0))
  r=self.investment(s);self.assertIsNone(r['error']);self.assertEqual((s.tier,s.current),(3,1))
 def test_investment_final_tier_requires_real_counter_progress(self):
  s=Session(description='Get 1 Character to Gear tier III',gear=12,advance=False);r=self.investment(s)
  self.assertIsNotNone(r['error']);self.assertEqual((s.tier,s.current),(3,0));self.assertEqual(len(s.calls),4)
 def test_partial_multi_piece_response_stops_before_tier_up_or_replay(self):
  s=Session(description='Get 1 Character to Gear tier III',gear=12,partial=True);r=self.investment(s)
  self.assertIsNotNone(r['error']);self.assertEqual(s.calls,['SlotEquipment']);self.assertEqual(len(s.slots),1);self.assertEqual(s.current,0)
 def test_batch_reserves_owned_duplicate_pieces_and_preserves_slot_action_counters(self):
  s=Session(gear=3);row=dict(kind='gear-slot',base='A',unitId='owned',slot=0,item='gear',equipment=[dict(id='gear',quantity=1)])
  batch=quests.upgrades.owned_slot_batch(s._initial,row)
  self.assertEqual(len(batch['slots']),3);self.assertEqual(sum(x['quantity'] for x in batch['equipment']),3)
  counted=dict(row,questCounter=dict(id='daily',current=0,target=1));self.assertIs(quests.upgrades.owned_slot_batch(s._initial,counted),counted)
 def test_investment_reserves_all_tiers_before_any_preparation(self):
  s=Session(description='Get 1 Character to Gear tier III',gear=11);r=self.investment(s)
  self.assertEqual(s.calls,[]);self.assertIsNone(r['error']);self.assertEqual(s.tier,1)
 def test_training_dependency_must_reach_gear_requirements_from_owned_droids(self):
  s=Session(gear=12);self.data['units']['A']['2']=['gear']*6;unit=decode(first(decode(first(s._initial,5,b'')),1))
  with patch.dict(self.data['equipment']['gear'],dict(level=2)),patch.object(quests.traincraft,'training',return_value=dict(target=2,credits=15)) as training:
   self.assertEqual(quests.tier_cost(s._initial,s.account(),unit,'A',target=3,allow_training=True),15);self.assertEqual(training.call_args.args[2],2)
  with patch.dict(self.data['equipment']['gear'],dict(level=2)),patch.object(quests.traincraft,'training',return_value=dict(target=1,credits=5)):
   self.assertIsNone(quests.tier_cost(s._initial,s.account(),unit,'A',target=3,allow_training=True))
 def test_missing_path_reports_exact_owned_input_and_recipe_ancestry(self):
  s=Session(gear=0,parts=1);unit=decode(first(decode(first(s._initial,5,b'')),1));missing=[]
  self.assertIsNone(quests.tier_cost(s._initial,s.account(),unit,'A',missing=missing))
  self.assertEqual((missing[0]['kind'],missing[0]['id']),('equipment','part'));self.assertEqual(missing[0]['path'],['gear'])
 def test_read_only_inspector_reports_only_affordable_non_crystal_offers(self):
  import shop
  s=Session(gear=0,parts=1);lesson=dict(id='lesson',activity='Get 1 Character to Gear tier III',current=0,target=1,investment=True,requirements=[dict(base='A',name='Character A',kind='gear',target=2)])
  offers=[dict(key='credits',iconId='part',name='Part',quantity=5,currency=1,price=20,iconType=11),dict(key='crystals',iconId='gear',name='Gear',quantity=5,currency=2,price=1,iconType=11),dict(key='expensive',iconId='part',name='Part',quantity=5,currency=1,price=101,iconType=11)]
  with patch.object(quests,'plans',return_value=[lesson]),patch.object(shop,'offers',return_value=offers):_,result=quests.inspect_investments(s,{},lambda _:None)
  self.assertEqual(s.calls,[]);self.assertTrue(result['readOnly']);self.assertEqual(result['results'][0]['candidates'][0]['missing'][0]['offers'][0]['key'],'credits')
  self.assertEqual(len(result['results'][0]['candidates'][0]['missing'][0]['offers']),1)
 def test_ready_quest_and_action_bound_prevent_extra_operations(self):
  s=Session();s.current=1;s.update();self.run_quest(s);self.assertEqual(s.calls,[])
  s=Session(description="Upgrade a character's gear level 1 time.");r=self.run_quest(s,maximum=1);self.assertEqual(s.calls,['SlotEquipment']);self.assertIsNone(r['error'])
 def test_unsupported_paid_recipe_or_cycle_never_spends(self):
  recipe=quests.traincraft.DATA['recipes']['recipe']
  for changes in [dict(requiredEraLevel=1),dict(craftRequirement={'unknown':1}),dict(ingredients=[dict(id='gear',type=11,minQuantity=1,maxQuantity=1)])]:
   with patch.dict(recipe,changes):
    s=Session(gear=0,parts=12);self.run_quest(s);self.assertEqual(s.calls,[])
 def test_invalid_limits_fail_before_account_loading(self):
  for payload in [dict(creditLimit=True),dict(maxActions=0),dict(crystalLimit=5)]:
   with self.assertRaises(ValueError):quests.run(None,payload,lambda _:None)
 def test_standalone_investment_action_excludes_single_slot_lessons(self):
  s=Session()
  with patch.object(quests.objectives,'overview',return_value=[dict(id='lesson',description='Equip Gear once',current=0,target=1)]):
   _,r=quests.run_investments(s,dict(creditLimit=100),lambda _:None)
  self.assertEqual(s.calls,[]);self.assertEqual(r['actions'],0)

class NativeGearLessonTests(unittest.TestCase):
 def test_native_five_character_raid_lesson_uses_exact_tier_and_child_counter(self):
  initial={21:[field(1,'Guild_Rancor_Tier_0')+field(3,1),field(1,'Guild_Rancor_Tier_0_2')+field(3,5)]}
  profile=dict(serverTime=1,roster=[dict(definition=base,gear=1,level=33,stars=3) for base in ('LUKESKYWALKER','REY','OLDBENKENOBI','MOFFGIDEONS1','DARKTROOPER')])
  rows=quests.plans(initial,profile);self.assertEqual(len(rows),1);self.assertEqual(rows[0]['id'],'Guild_Rancor_Tier_0_2')
  self.assertTrue(rows[0]['investment']);self.assertEqual(len(rows[0]['requirements']),5)
  self.assertTrue(all(r['kind']=='gear' and r['target']==3 for r in rows[0]['requirements']))
 def test_real_native_lessons_are_recognized_with_their_task_counters(self):
  for parent in ('Protocol_Gear_1','Protocol_Equip_Gear','daily_slot_equipment_pre_episoes'):
   meta=quests.objectives.DATA[parent];task=(meta.get('task') or [dict(id=parent)])[0]['id']
   initial={21:[field(1,parent)+field(3,1)]}
   if task!=parent:initial[21].append(field(1,task)+field(3,1))
   rows=quests.plans(initial,dict(serverTime=1));self.assertEqual(len(rows),1,parent);self.assertEqual(rows[0]['id'],task)

if __name__=='__main__':unittest.main()
