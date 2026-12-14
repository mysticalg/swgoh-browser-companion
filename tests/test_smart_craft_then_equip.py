"""Prepare eligible current-tier gear, then equip its owned set in one request."""
import copy,unittest
from contextlib import ExitStack
from unittest.mock import patch
from snapshot_native_fixture import NativeFixture
from protocol import decode,field,first,text,profile_from_initial
import smart_snapshot as local,upgrades,traincraft,account_updates

BASE='OLDBENKENOBI';PIECES=['piece-'+str(i) for i in range(6)]
REQUIREMENTS=[dict(base=BASE,name='Old Ben',kind='gear',target=2)]

def recipe(item,ingredients=None,credits=10):
 return dict(id='recipe-'+item,result=dict(minQuantity=1,maxQuantity=1),ingredients=ingredients or [dict(type=7,id='material',minQuantity=1,maxQuantity=1),dict(type=3,id='GRIND',minQuantity=credits,maxQuantity=credits)])

class CraftEquipFixture(NativeFixture):
 def __init__(self):
  super().__init__();self.tier=1;self.slots={};self.gear={};self.materials=6;self.credits=100;self.slot_requests=[]
 def unit(self):return field(1,'unit')+field(2,BASE+':SEVEN_STAR')+field(8,7)+field(9,85)+field(19,self.tier)+b''.join(field(18,field(1,item)+field(2,slot)) for slot,item in sorted(self.slots.items()))
 def initial(self):
  initial=super().initial();initial[5]=[field(1,self.unit())+field(9,field(1,1)+field(2,self.credits))+field(9,field(1,2)+field(2,self.wallet))+field(5,field(1,'material')+field(2,self.materials))+b''.join(field(10,field(1,item)+field(2,quantity)) for item,quantity in self.gear.items())]
  return initial
 def rpc(self,service,method,payload=b''):
  if method not in ('Craft','SlotEquipment','TierUpUnit'):return super().rpc(service,method,payload)
  self.calls.append(method);self._last_rpc_updates=[];request=decode(payload)
  if method=='Craft':
   item=text(request,1).removeprefix('recipe-');assert item in PIECES
   self.materials-=1;self.credits-=10;self.gear[item]=self.gear.get(item,0)+1
   assert self.materials>=0 and self.credits>=0
   delta=field(1,field(13,field(1,item)+field(2,1)))+field(2,field(4,field(1,'material')+field(2,1))+field(1,field(1,1)+field(2,10)))
  elif method=='SlotEquipment':
   slots=[(first(decode(raw),2),text(decode(raw),1)) for raw in request[2]];self.slot_requests.append(slots)
   for slot,item in slots:
    assert slot not in self.slots and self.gear.get(item,0)>0
    self.gear[item]-=1;self.slots[slot]=item
   delta=field(1,field(2,self.unit()))+field(2,b''.join(field(13,field(1,item)+field(2,1)) for _,item in slots))
  else:
   assert len(self.slots)==6
   self.tier=first(request,2);self.slots={};delta=field(1,field(2,self.unit()))
  return {1:[delta]}

class SmartCraftThenEquipTests(unittest.TestCase):
 def setUp(self):
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  for context in (patch.object(account_updates,'publish'),patch.object(account_updates,'publish_projection'),patch.object(account_updates,'operation_scope',return_value='craft-equip-fixture'),
                  patch.dict(upgrades.DATA['units'],{BASE:{'1':PIECES}}),
                  patch.dict(upgrades.DATA['equipment'],{item:dict(level=1,rarity=0) for item in PIECES}),
                  patch.dict(traincraft.DATA['gearRecipes'],{item:'recipe-'+item for item in PIECES}),
                  patch.dict(traincraft.DATA['recipes'],{'recipe-'+item:recipe(item) for item in PIECES})):
   self.stack.enter_context(context)
 def run_upgrade(self,session,budget=100,maximum=8):
  @local.tracked(end_only=True)
  def run(session):return upgrades.run(session,dict(legendGoal='QUESTS',creditLimit=budget),lambda _:None,requirements=REQUIREMENTS,max_actions=maximum)
  return run(session)
 def row(self):return dict(base=BASE,name='Old Ben',unitId='unit',kind='gear-slot',target=1,item=PIECES[0],slot=0,gearBatchAllowed=True,authorizedGearTarget=2,credits=0,materials=[],equipment=[dict(id=PIECES[0],quantity=1)])
 def test_six_crafts_precede_one_slot_request_then_one_tier_raise_with_two_reads(self):
  session=CraftEquipFixture();profile,result=self.run_upgrade(session)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.calls,['GetInitialData']+['Craft']*6+['SlotEquipment','TierUpUnit','GetInitialData'])
  self.assertEqual(session.slot_requests,[list(enumerate(PIECES))]);self.assertEqual(result['creditsSpent'],60)
  self.assertEqual(session.materials,0);self.assertEqual(profile['roster'][0]['gear'],2)
  self.assertEqual(result['snapshotStats']['remoteSnapshots'],2);self.assertEqual(result['snapshotStats']['fallbacks'],0)
 def test_partial_credit_budget_equips_existing_piece_without_preparatory_spend(self):
  session=CraftEquipFixture();session.gear[PIECES[0]]=1
  _,result=self.run_upgrade(session,budget=5,maximum=4)
  self.assertIsNone(result['error'],result);self.assertEqual(session.calls,['GetInitialData','SlotEquipment','GetInitialData'])
  self.assertEqual(session.slot_requests,[[(0,PIECES[0])]]);self.assertEqual(result['creditsSpent'],0)
 def test_daily_single_action_keeps_owned_equip_ahead_of_any_craft(self):
  session=CraftEquipFixture();session.gear[PIECES[0]]=1
  _,result=self.run_upgrade(session,maximum=1)
  self.assertIsNone(result['error']);self.assertEqual(session.calls,['GetInitialData','SlotEquipment','GetInitialData'])
  self.assertEqual(result['creditsSpent'],0)
 def test_last_bounded_action_equips_the_prepared_set_instead_of_crafting_more(self):
  session=CraftEquipFixture();session.gear[PIECES[0]]=1
  _,result=self.run_upgrade(session,maximum=2)
  self.assertIsNone(result['error'],result)
  self.assertEqual(session.calls,['GetInitialData','Craft','SlotEquipment','GetInitialData'])
  self.assertEqual(session.slot_requests,[[(0,PIECES[0]),(1,PIECES[1])]])
 def test_preparation_excludes_level_and_star_blocked_pieces(self):
  session=CraftEquipFixture();session.gear[PIECES[0]]=1;initial=session.initial();profile=profile_from_initial(session,initial)
  with patch.dict(upgrades.DATA['equipment'],{item:dict(level=86,rarity=0) for item in PIECES[1:]}):
   self.assertEqual(upgrades.craft_before_slot_batch(initial,profile,self.row(),100),self.row())
  with patch.dict(upgrades.DATA['equipment'],{item:dict(level=1,rarity=9) for item in PIECES[1:]}):
   self.assertEqual(upgrades.craft_before_slot_batch(initial,profile,self.row(),100),self.row())
 def test_quest_counter_and_disallowed_batch_rows_keep_the_single_action(self):
  session=CraftEquipFixture();session.gear[PIECES[0]]=1;initial=session.initial();profile=profile_from_initial(session,initial)
  for guard in (dict(questCounter=dict(id='slot-quest',current=0,target=1)),dict(gearBatchAllowed=False)):
   row={**self.row(),**guard}
   self.assertEqual(upgrades.craft_before_slot_batch(initial,profile,row,100),row)
   self.assertEqual(upgrades.owned_slot_batch(initial,row),row)
 def test_duplicate_slots_and_subrecipes_reserve_original_equippable_piece(self):
  session=CraftEquipFixture();session.gear[PIECES[0]]=1;initial=session.initial();profile=profile_from_initial(session,initial)
  # A duplicate required slot must be crafted even though one copy is held.
  pieces=[PIECES[0],PIECES[0],*PIECES[2:]]
  with patch.dict(upgrades.DATA['units'],{BASE:{'1':pieces}}):
   row=upgrades.craft_before_slot_batch(initial,profile,self.row(),100)
   self.assertEqual(row['kind'],'craft');self.assertEqual(row['item'],PIECES[0])
  # Piece1 consumes Piece0. Reserve the slot's copy, craft an extra input
  # first, then allow the known Piece1 recipe to consume only that extra.
  ingredient=dict(type=11,id=PIECES[0],minQuantity=1,maxQuantity=1)
  with patch.dict(traincraft.DATA['recipes'],{'recipe-'+PIECES[1]:recipe(PIECES[1],[ingredient])}):
   row=upgrades.craft_before_slot_batch(initial,profile,self.row(),100)
   self.assertEqual(row['item'],PIECES[0]);self.assertEqual(row['equipment'],[])
   session.gear[PIECES[0]]=2;initial=session.initial();profile=profile_from_initial(session,initial)
   row=upgrades.craft_before_slot_batch(initial,profile,self.row(),100)
   self.assertEqual(row['item'],PIECES[1]);self.assertEqual(row['equipment'],[dict(id=PIECES[0],quantity=1)])

if __name__=='__main__':unittest.main()
