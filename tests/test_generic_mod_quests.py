import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import modquests,traincraft

QUEST=dict(id='episode',claimed=False,ready=False,current=0,target=3,description='Slice a Mod 3 times',tasks=[])
def mod(id,tier=1,speed=15,primary_speed=0):
 primary=field(3,5 if primary_speed else 1)+field(6,(primary_speed or 1000)*10**8)
 secondary=field(3,5)+field(6,speed*10**8)
 return field(1,id)+field(2,'151')+field(4,15)+field(5,tier)+field(12,field(2,primary))+field(13,field(2,secondary))
def inventory(mods,materials=1000):
 ids={cost['id'] for recipe in modquests.DATA['151']['tiers'].values() for cost in recipe['ingredients'] if cost['type']==7}
 return {5:[b''.join(field(13,m) for m in mods)+b''.join(field(5,field(1,id)+field(2,materials)) for id in ids)]}

class GenericModQuestTests(unittest.TestCase):
 def test_counted_hyperdrive_slices_select_the_exact_native_transition(self):
  for suffix,tier,target,method in [('5C',2,3,'TierMod'),('5B',3,4,'TierMod'),('5A',4,5,'TierMod'),('6*',5,1,'PromoteMod')]:
   quest=dict(QUEST,description='Slice 7 mods to '+suffix,target=7)
   with patch.object(modquests.objectives,'overview',return_value=[quest]):
    row=modquests.plans(inventory([mod('slow',tier=tier,speed=5),mod('best',tier=tier,speed=20)]),dict(serverTime=1,currencies=[]))[0]
   self.assertEqual(row['modId'],'best');self.assertEqual(row['target'],target);self.assertEqual(row.get('method','TierMod'),method)
 def test_counted_slice_does_not_consume_materials_on_the_wrong_tier(self):
  quest=dict(QUEST,description='Slice 7 mods to 5A',target=7)
  with patch.object(modquests.objectives,'overview',return_value=[quest]):
   row=modquests.plans(inventory([mod('wrong',tier=2)]),dict(serverTime=1,currencies=[]))[0]
  self.assertTrue(row['blocked']);self.assertNotIn('modId',row)
 def test_counted_headline_and_child_are_not_both_executed(self):
  quest=dict(QUEST,description='Slice 7 mods to 5C',target=7,tasks=[dict(id='child',description='Slice 7 mods to 5C',current=0,target=7,claimed=False)])
  with patch.object(modquests.objectives,'overview',return_value=[quest]):
   rows=modquests.plans(inventory([mod('m',tier=2)]),dict(serverTime=1,currencies=[]))
  self.assertEqual(len(rows),1);self.assertEqual(rows[0]['taskId'],'child')
 def test_selection_uses_owned_recipe_budget_and_secondary_speed(self):
  initial=inventory([mod('expensive',tier=4,speed=20),mod('best',speed=15),mod('arrow',speed=5,primary_speed=30)])
  profile=dict(serverTime=1,currencies=[dict(type=1,quantity=500000)])
  with patch.object(modquests.objectives,'overview',return_value=[QUEST]):
   row=modquests.plans(initial,profile,credit_limit=18000)[0]
  self.assertEqual(row['modId'],'best');self.assertEqual(row['credits'],18000)
  self.assertEqual(row['target'],2)
 def test_nested_generic_task_is_not_duplicated_and_completed_task_is_skipped(self):
  q=dict(QUEST,tasks=[dict(id='task',description=QUEST['description'],current=2,target=3,claimed=False)])
  with patch.object(modquests.objectives,'overview',return_value=[q]):
   rows=modquests.plans(inventory([mod('m')]),dict(serverTime=1,currencies=[]))
  self.assertEqual(len(rows),1);self.assertEqual(rows[0]['taskId'],'task')
  q['tasks'][0]['current']=3
  with patch.object(modquests.objectives,'overview',return_value=[q]):
   self.assertEqual(modquests.plans(inventory([mod('m')]),dict(serverTime=1,currencies=[])),[])
 def test_counter_and_materials_are_checked_on_each_slice_until_target(self):
  class Session:
   def __init__(self):
    self._initial=inventory([mod('m')]);self.calls=[];self.credits=500000;self.count=0
   def account(self):return dict(serverTime=1,currencies=[dict(type=1,quantity=self.credits),dict(type=2,quantity=50)])
   def rpc(self,service,method,payload):
    self.calls.append((service,method,payload))
    inv=decode(first(self._initial,5));m=decode(inv[13][0]);tier=first(m,5)
    costs=modquests.DATA['151']['tiers'][str(tier)]['ingredients'];owned=traincraft.counts(inv,5)
    for cost in costs:
     if cost['type']==3:self.credits-=cost['minQuantity']
     else:owned[cost['id']]-=cost['minQuantity']
    self._initial={5:[field(13,mod('m',tier=tier+1))+b''.join(field(5,field(1,id)+field(2,amount)) for id,amount in owned.items())]}
    self.count+=1;return {}
  session=Session()
  def quests(*args):return [dict(QUEST,current=session.count,ready=session.count>=3)]
  with patch.object(modquests.objectives,'overview',side_effect=quests),patch.object(modquests,'finish_snapshot',side_effect=lambda s,p:p):
   _,result=modquests.run(session,dict(creditLimit=200000),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(session.count,3)
  self.assertEqual(len(result['results']),3);self.assertEqual(result['creditsSpent'],117000)
  self.assertEqual(result['crystalsSpent'],0)
  self.assertTrue(all(c[:2]==('StatModRpc','TierMod') for c in session.calls))
 def test_missing_stats_or_materials_cannot_trigger_a_request(self):
  class Session:
   _initial=inventory([mod('m',speed=0)],materials=0)
   def account(self):return dict(serverTime=1,currencies=[])
   def rpc(self,*args):raise AssertionError('No mutation permitted')
  with patch.object(modquests.objectives,'overview',return_value=[QUEST]),patch.object(modquests,'finish_snapshot',side_effect=lambda s,p:p):
   _,result=modquests.run(Session(),dict(creditLimit=0),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(result['results'][0]['status'],'blocked')

if __name__=='__main__':unittest.main()
