import sys,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questcollection as quests
from protocol import field,decode,text

META={'A':dict(type=1,categories=['alignment_light']),'B':dict(type=1,categories=['alignment_dark']),'C':dict(type=1,categories=['alignment_light']),'S':dict(type=2,categories=['alignment_dark']),'T':dict(type=2,categories=['alignment_dark']),'U':dict(type=2,categories=['alignment_light'])}
def recipe(base,cost=100):
 kind=META[base]['type']
 return dict(base=base,name=base,type=kind,stars=1,recipe='create_'+base,unlockLevel=0,craftRequirement=None,requiredEraLevel=0,ingredients=[dict(id='unitshard_'+base,type=7,minQuantity=10,maxQuantity=10),dict(id='SHIPGRIND' if kind==2 else 'GRIND',type=3,minQuantity=cost,maxQuantity=cost)])

class Session:
 def __init__(self,quest='character-collect-light5',advance=True,owned=(),shards=None,wrong_cost=False,wrong_shards=False,crystal_debit=0):
  self.quest=quest;self.advance=advance;self.owned=set(owned);self.materials={base:10 for base in (shards if shards is not None else META)};self.credits=1000;self.ship_credits=1000;self.crystals=300;self.current=0;self.calls=[]
  self.wrong_cost=wrong_cost;self.wrong_shards=wrong_shards;self.crystal_debit=crystal_debit;self.update()
 def update(self):
  self._initial={21:[field(1,self.quest)+field(2,self.current)+field(3,2)],5:[b''.join(field(5,field(1,'unitshard_'+base)+field(2,count)) for base,count in self.materials.items())+b''.join(field(1,field(2,base+':ONE_STAR')+field(8,1)+field(9,1)) for base in self.owned)]}
 def account(self):return dict(level=85,serverTime=1,currencies=[dict(type=1,quantity=self.credits),dict(type=19,quantity=self.ship_credits),dict(type=2,quantity=self.crystals)],roster=[dict(definition=base) for base in self.owned])
 def rpc(self,service,method,payload):
  if (service,method)!=('CraftingRpc','Craft'):raise AssertionError('Only native unit unlocks allowed')
  base=text(decode(payload),1).removeprefix('create_');self.calls.append(base)
  cost=next(row for row in quests.unlocks.UNITS if row['base']==base)['ingredients'][1]['minQuantity']+int(self.wrong_cost)
  if META[base]['type']==2:self.ship_credits-=cost
  else:self.credits-=cost
  self.crystals-=self.crystal_debit
  self.materials[base]-=0 if self.wrong_shards else 10;self.owned.add(base)
  if self.advance:self.current+=1
  self.update();return {}

class CollectionQuestTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.stack.enter_context(patch.object(quests,'UNITS',META))
  self.stack.enter_context(patch.object(quests.unlocks,'UNITS',[recipe('A',100),recipe('B',1),recipe('C',200),recipe('S',50),recipe('T',60),recipe('U',1)]))
 def test_activate_alignment_lessons_use_native_alignment_and_owned_shards(self):
  s=Session(quest='Collection_Activate_DarkSide_Characters')
  # The real lesson is a parent with a native task counter. Supply this
  # current-state view while exercising real quote/recipe/debit checks.
  def overview(*args,**kwargs):return [dict(id='activation',claimed=False,ready=False,tasks=[dict(id='activation-task',description='Activate 3 Dark Side Characters',current=s.current,target=3)])]
  with patch.object(quests.objectives,'overview',side_effect=overview):_,r=quests.run(s,dict(creditLimit=10),lambda _:None)
  self.assertEqual(s.calls,['B']);self.assertEqual(s.current,1);self.assertEqual(r['creditsSpent'],1);self.assertEqual(r['results'][0]['status'],'progress verified')
 def test_named_activation_uses_native_base_instead_of_another_cheap_unit(self):
  s=Session()
  def overview(*args,**kwargs):return [dict(id='activation',claimed=False,ready=False,tasks=[dict(id='activation-task',description='Activate the displayed character',link='UNIT_DETAILS?unit_meta=BASE_ID&base_id=C',current=s.current,target=1)])]
  with patch.object(quests.objectives,'overview',side_effect=overview),patch.object(quests.objectives,'native_unit_target',return_value='C'):
   _,r=quests.run(s,dict(creditLimit=200),lambda _:None)
  self.assertEqual(s.calls,['C']);self.assertEqual(r['creditsSpent'],200);self.assertEqual(r['results'][0]['status'],'progress verified')
 def test_named_activation_missing_native_target_does_not_guess_or_unlock(self):
  s=Session();row=dict(id='activation',description='Activate an ambiguous character',current=0,target=1,claimed=False,ready=False)
  with patch.object(quests.objectives,'overview',return_value=[row]):_,r=quests.run(s,dict(creditLimit=1000),lambda _:None)
  self.assertEqual(s.calls,[])
 def test_character_collection_unlocks_only_matching_alignment_from_owned_shards(self):
  s=Session();_,r=quests.run(s,dict(creditLimit=300),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(s.calls,['A','C']);self.assertEqual((s.current,r['unlocked'],r['creditsSpent'],r['crystalsSpent']),(2,2,300,0));self.assertTrue(all(row['status']=='progress verified' for row in r['results']))
 def test_ship_collection_uses_ship_materials_without_regular_credit_or_energy_spending(self):
  s=Session(quest='ship_dark_acquired_unlock_requirement_01');_,r=quests.run(s,dict(creditLimit=0,shipCreditLimit=110),lambda _:None)
  self.assertIsNone(r['error']);self.assertEqual(s.calls,['S','T']);self.assertEqual((r['shipMaterialsSpent'],r['creditsSpent'],r['crystalsSpent']),(110,0,0));self.assertEqual(s.current,2)
 def test_missing_shards_owned_units_and_zero_limits_do_not_trigger_unlocks(self):
  for options,payload in [(dict(shards=[]),dict(creditLimit=1000)),(dict(owned=['A','C']),dict(creditLimit=1000)),({},dict(creditLimit=0))]:
   s=Session(**options);_,r=quests.run(s,payload,lambda _:None);self.assertEqual(s.calls,[]);self.assertEqual(r['unlocked'],0)
 def test_credit_cap_stops_after_the_first_affordable_collection_unlock(self):
  s=Session();_,r=quests.run(s,dict(creditLimit=150),lambda _:None);self.assertEqual(s.calls,['A']);self.assertEqual(r['creditsSpent'],100)
 def test_counter_stall_is_not_followed_by_more_unlocks_on_this_or_a_later_pass(self):
  s=Session(advance=False)
  for _ in range(2):_,r=quests.run(s,dict(creditLimit=1000),lambda _:None)
  self.assertEqual(s.calls,['A']);self.assertEqual(s.current,0)
 def test_incorrect_cost_or_material_debit_stops_without_retry(self):
  for options in [dict(wrong_cost=True),dict(wrong_shards=True),dict(crystal_debit=1)]:
   s=Session(**options);_,r=quests.run(s,dict(creditLimit=1000),lambda _:None)
   self.assertEqual(s.calls,['A']);self.assertIn('did not match',r['error']);self.assertEqual(r['crystalsSpent'],options.get('crystal_debit',0))
 def test_uncertain_request_is_not_retried(self):
  s=Session()
  with patch.object(s,'rpc',side_effect=TimeoutError) as rpc:_,r=quests.run(s,dict(creditLimit=1000),lambda _:None)
  self.assertEqual(rpc.call_count,1);self.assertIn('could not be confirmed',r['error'])
 def test_locked_and_pass_gated_collection_objectives_do_not_consume_shards(self):
  s=Session();row=dict(id='test',description='Collect 2 light side characters',current=0,target=2,claimed=False,ready=False)
  for changes in [dict(passGated=True),dict(claimBlocked='locked'),dict(shardRequirements=[{}])]:
   with patch.object(quests.objectives,'overview',return_value=[dict(row,**changes)]):_,r=quests.run(s,dict(creditLimit=1000),lambda _:None)
   self.assertEqual(s.calls,[])
 def test_reward_log_records_each_actual_new_unit_once(self):
  s=Session()
  with patch.object(quests,'emit') as emit:_,r=quests.run(s,dict(creditLimit=300),lambda _:None)
  rewards=[call.args[2][0] for call in emit.call_args_list if len(call.args)>2]
  self.assertEqual([(row['id'],row['quantity']) for row in rewards],[('A',1),('C',1)]);self.assertEqual(sum(row['quantity'] for row in r['rewards']),2)
 def test_invalid_or_premium_spending_options_are_rejected(self):
  for payload in [dict(creditLimit=True),dict(shipCreditLimit=-1),dict(maxUnlocks=0),dict(crystalLimit=1)]:
   with self.subTest(payload=payload),self.assertRaises(ValueError):quests.run(None,payload,lambda _:None)
 def test_complete_all_can_unlock_ships_with_upgrades_enabled_and_farming_purchases_disabled(self):
  import questcomplete as complete
  for enabled in (False,True):
   s=Session(quest='ship_dark_acquired_unlock_requirement_01');empty=lambda *a,**k:(s.account(),dict(results=[]))
   with self.subTest(upgrades=enabled),ExitStack() as stack:
    for module,name in ((complete.objectives,'run'),(complete.questlevels,'run'),(complete.questmissions,'run'),(complete.questcombat,'run'),(complete.smart,'run'),(complete.upgrades,'run'),(complete.modquests,'run'),(complete.fleet,'quest_upgrades')):stack.enter_context(patch.object(module,name,side_effect=empty))
    stack.enter_context(patch.object(complete.objective_resources,'farm',side_effect=AssertionError('Farming is disabled')))
    stack.enter_context(patch.object(complete.shop,'buy',side_effect=AssertionError('Purchases are disabled')))
    _,result=complete.run(s,dict(maxPasses=1,autoUpgrades=enabled,autoFarming=False,autoResources=False,creditLimit=0,crystalLimit=0),lambda _:None)
   self.assertIsNone(result['error'],result);self.assertEqual(s.calls,['S','T'] if enabled else [])
   self.assertEqual(result['creditsSpent'],0);self.assertEqual(result['crystalsSpent'],0)
 def test_required_ship_unlock_uses_owned_ship_currency_when_resource_purchases_are_disabled(self):
  import questcomplete as complete
  s=Session(quest='ship_dark_acquired_unlock_requirement_01',shards=['S']);empty=lambda *a,**k:(s.account(),dict(results=[]))
  with ExitStack() as stack:
   for module,name in ((complete.objectives,'run'),(complete.questlevels,'run'),(complete.questmissions,'run'),(complete.questcombat,'run'),(complete.smart,'run'),(complete.upgrades,'run'),(complete.modquests,'run'),(complete.fleet,'quest_upgrades'),(complete.questcollection,'run')):stack.enter_context(patch.object(module,name,side_effect=empty))
   stack.enter_context(patch.object(complete.objectives,'unlock_targets',return_value={'S'}))
   emit=stack.enter_context(patch.object(complete,'emit'))
   _,result=complete.run(s,dict(maxPasses=1,autoUpgrades=True,autoFarming=False,autoResources=False,creditLimit=0,crystalLimit=0),lambda _:None)
  self.assertIsNone(result['error'],result);self.assertEqual(s.calls,['S']);self.assertEqual(s.ship_credits,950)
  gained=[call.args[2][0] for call in emit.call_args_list if len(call.args)>2]
  self.assertEqual([(row['category'],row['id'],row['quantity']) for row in gained],[('Ships','S',1)])

class NativeCollectionMetadataTests(unittest.TestCase):
 def test_real_activation_lessons_resolve_native_rey_and_kylo_base_ids(self):
  for parent,task,base in [('Protocol_Activate_Ewok_Scout','Protocol_Activate_Ewok_Scout_1','REY'),('Protocol_Activate_Royal_Guard','Protocol_Activate_Royal_Guard_1','KYLORENUNMASKED')]:
   initial={21:[field(1,parent)+field(3,1),field(1,task)+field(3,1)]}
   rows=quests.plans(initial,dict(serverTime=1));self.assertEqual(len(rows),1);self.assertEqual(quests.eligible_bases(rows[0]),{base})
  for parent,task in [('Collection_Activate_DarkSide_Characters','Collection_Activate_DarkSide_Characters_1'),('Collection_Activate_DarkSide_Characters_2','Collection_Activate_DarkSide_Characters_2_1')]:
   initial={21:[field(1,parent)+field(3,1),field(1,task)+field(3,3)]}
   rows=quests.plans(initial,dict(serverTime=1));self.assertEqual(len(rows),1);self.assertEqual(rows[0]['alignment'],'alignment_dark')
 def test_alignment_is_resolved_from_actual_native_category_tags_for_characters_and_ships(self):
  characters=quests.eligible_bases(dict(unitType=1,alignment='alignment_light'))
  ships=quests.eligible_bases(dict(unitType=2,alignment='alignment_dark'))
  self.assertIn('AHSOKATANO',characters);self.assertNotIn('DARKTROOPER',characters);self.assertNotIn('SITHINFILTRATOR',characters)
  self.assertIn('SITHINFILTRATOR',ships);self.assertIn('CAPITALSTARDESTROYER',ships);self.assertNotIn('AHSOKATANO',ships)

if __name__=='__main__':unittest.main()
