import sys,unittest
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questgear as quests
from protocol import field,decode,first,text

class Session:
 def __init__(self,description='Equip Gear once',target=1,gear=6,parts=0,advance=True,wrong=False):
  self.description=description;self.target=target;self.current=0;self.gear=gear;self.parts=parts;self.tier=1;self.slots={};self.credits=100;self.calls=[];self.advance=advance;self.wrong=wrong;self.update()
 def update(self):
  u=field(1,'owned')+field(2,'A:ONE_STAR')+field(8,1)+field(9,1)+field(19,self.tier)+b''.join(field(18,field(1,id)+field(2,slot)) for slot,id in self.slots.items())
  self._initial={5:[field(1,u)+field(10,field(1,'gear')+field(2,self.gear))+field(10,field(1,'part')+field(2,self.parts))],21:[field(1,'lesson')+field(2,self.current)+field(3,self.target)]}
 def account(self):return dict(serverTime=1,level=85,currencies=[dict(type=1,quantity=self.credits),dict(type=2,quantity=50)],roster=[dict(definition='A',level=1,stars=1,gear=self.tier,relic=0)])
 def rpc(self,service,method,payload):
  p=decode(payload);self.calls.append(method)
  if method=='Craft':self.parts-=2;self.gear+=1;self.credits-=10
  elif method=='SlotEquipment':
   slot=decode(first(p,2));self.slots[first(slot,2)]=text(slot,1);self.gear-=1
   if self.advance and not self.description.startswith('Upgrade'):self.current+=1
  elif method=='TierUpUnit':
   assert len(self.slots)==6;self.tier=first(p,2);self.slots={}
   if self.advance:self.current+=1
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
  self.assertIsNone(r['error']);self.assertEqual(s.calls,['SlotEquipment']*6+['TierUpUnit']);self.assertEqual((s.tier,s.current),(2,1))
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

class NativeGearLessonTests(unittest.TestCase):
 def test_real_native_lessons_are_recognized_with_their_task_counters(self):
  for parent in ('Protocol_Gear_1','Protocol_Equip_Gear','daily_slot_equipment_pre_episoes'):
   meta=quests.objectives.DATA[parent];task=(meta.get('task') or [dict(id=parent)])[0]['id']
   initial={21:[field(1,parent)+field(3,1)]}
   if task!=parent:initial[21].append(field(1,task)+field(3,1))
   rows=quests.plans(initial,dict(serverTime=1));self.assertEqual(len(rows),1,parent);self.assertEqual(rows[0]['id'],task)

if __name__=='__main__':unittest.main()
