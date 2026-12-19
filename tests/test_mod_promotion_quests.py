import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field
import modquests

QUEST=dict(id='q',claimed=False,ready=False,description='Slice a Rarity 5 Tier A mod to Rarity 6 Tier E',current=0,target=1,tasks=[])
def mod(id='mod',definition='151',tier=5,speed=10):
 stat=field(3,5)+field(6,speed*10**8)
 return field(1,id)+field(2,definition)+field(4,15)+field(5,tier)+field(12,field(2,stat))
def materials(recipe,quantity=None):
 return b''.join(field(5,field(1,c['id'])+field(2,c['minQuantity'] if quantity is None else quantity)) for c in recipe['ingredients'] if c['type']==7)

class ModPromotionQuestTests(unittest.TestCase):
 def test_insufficient_credit_allowance_never_sends_a_promotion(self):
  from unittest.mock import Mock
  recipe=modquests.PROMOTIONS['151']['recipe']
  session=Mock();session._initial={5:[field(13,mod())+materials(recipe)]}
  session.account.return_value=dict(serverTime=1,currencies=[dict(type=1,quantity=500000)])
  with patch.object(modquests.objectives,'overview',return_value=[QUEST]),patch.object(modquests,'finish_snapshot',side_effect=lambda s,p:p):
   _,result=modquests.run(session,dict(creditLimit=199999,questId='q'),lambda _:None)
  session.rpc.assert_not_called();self.assertEqual(result['creditsSpent'],0)
  self.assertIn('allowance',result['results'][0]['reason'])

 def test_real_promotion_recipe_and_speed_selection(self):
  recipe=modquests.PROMOTIONS['151']['recipe']
  initial={5:[field(13,mod('slow',speed=5))+field(13,mod('fast',speed=20)+field(11,1))+materials(recipe)]}
  with patch.object(modquests.objectives,'overview',return_value=[QUEST]):
   row=modquests.plans(initial,dict(serverTime=1,currencies=[]))[0]
  self.assertEqual((row['modId'],row['method'],row['targetDefinition'],row['target']),('fast','PromoteMod','161',1))
  self.assertEqual(row['credits'],200000)
  self.assertEqual({r['id']:r['quantity'] for r in row['materials']},{'MOD_SLICING_SALVAGE_TIER05_05':50,'MOD_SLICING_SALVAGE_TIER05_06':50,'MOD_SLICING_PROMOTION_MATERIAL_T5_TO_T6':20})

 def test_does_not_promote_an_equipped_mod_on_a_low_gear_unit_or_pass_quest(self):
  initial={5:[field(1,field(19,11)+field(21,mod()))]}
  with patch.object(modquests.objectives,'overview',return_value=[QUEST]):
   self.assertTrue(modquests.plans(initial,dict(serverTime=1,currencies=[]))[0]['blocked'])
  with patch.object(modquests.objectives,'overview',return_value=[dict(QUEST,passGated=True)]):
   self.assertEqual(modquests.plans(initial,dict(serverTime=1)),[])

 def test_promotion_checks_definition_debits_and_the_specific_quest_counter(self):
  for correct_definition,advance in [(True,True),(False,True),(True,False)]:
   with self.subTest(correct_definition=correct_definition,advance=advance):
    recipe=modquests.PROMOTIONS['151']['recipe']
    class Session:
     def __init__(self):self.calls=[];self._initial={5:[field(13,mod())+materials(recipe)]}
     def account(self):return dict(serverTime=1,currencies=[dict(type=1,quantity=500000 if not self.calls else 300000),dict(type=2,quantity=39)])
     def rpc(self,service,method,payload):
      self.calls.append((service,method,payload));self._initial={5:[field(13,mod(definition='161' if correct_definition else '151',tier=1))+materials(recipe,0)]};return {}
    session=Session()
    def quests(*args):return [dict(QUEST,current=int(bool(session.calls) and advance),claimed=False,ready=bool(session.calls) and advance)]
    with patch.object(modquests.objectives,'overview',side_effect=quests),patch.object(modquests,'finish_snapshot',side_effect=lambda s,p:p):
     _,result=modquests.run(session,{},lambda _:None)
    self.assertEqual(session.calls,[('StatModRpc','PromoteMod',field(1,'mod'))])
    self.assertEqual(result['results'][0]['status'],'progress verified' if correct_definition and advance else 'unverified')
    self.assertEqual(bool(result['error']),not (correct_definition and advance))

if __name__=='__main__':unittest.main()
