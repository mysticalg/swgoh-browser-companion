import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first,text
import objectives,traincraft,upgrades

def unit(base,stars=6,level=50):
 return field(1,'unit-'+base)+field(2,base+':SIX_STAR')+field(8,stars)+field(9,level)
def materials_for(base,stars):
 return {row['id']:row['quantity'] for row in traincraft.DATA['promotionChains'][base][str(stars)]['materials']}
def inventory(units,materials):
 return b''.join(field(1,u) for u in units)+b''.join(field(5,field(1,id)+field(2,qty)) for id,qty in materials.items())

class PromotionActionQuestTests(unittest.TestCase):
 def test_fixed_seven_star_action_requires_an_affordable_new_seven_star_unit(self):
  partial=materials_for('WICKET',5)
  initial={5:[inventory([unit('WICKET',5),unit('LUKESKYWALKER',7)],partial)]}
  counter=dict(id='q',current=0,target=1)
  self.assertEqual(objectives.promotion_actions(initial,{},1,7,counter),[])
  any_star=objectives.promotion_actions(initial,{},1,None,counter,characters_only=True)
  self.assertEqual((any_star[0]['base'],any_star[0]['target']),('WICKET',6))
 def test_one_real_promotion_must_advance_counter_before_any_other_promotion(self):
  for advance in (True,False):
   with self.subTest(counter_advances=advance):
    class Session:
     def __init__(self):
      self.calls=[];self.current=4;self.stars=6;self.materials={**materials_for('WICKET',6),**materials_for('GREEDO',6)};self.snapshot()
     def snapshot(self):
      self._initial={21:[field(1,'promote')+field(2,self.current)+field(3,5)],5:[inventory([unit('WICKET',self.stars,85),unit('GREEDO',6,50)],self.materials)]}
     def account(self):
      return dict(level=85,serverTime=1,currencies=[dict(type=1,quantity=1000),dict(type=2,quantity=39)],roster=[dict(definition='WICKET',stars=self.stars),dict(definition='GREEDO',stars=6)])
     def rpc(self,service,method,payload):
      if (service,method)!=('UnitRpc','PromoteUnit'):raise AssertionError('Unexpected action')
      if text(decode(payload),1)!='unit-WICKET':raise AssertionError('Unexpected unit')
      self.calls.append(method);self.stars=7
      for id,qty in materials_for('WICKET',6).items():self.materials[id]-=qty
      if advance:self.current+=1
      self.snapshot();return {}
    s=Session()
    meta=dict(type=2,nameKey='Promotion achievement',descKey='Promote {0} character(s)',task=[])
    with patch.dict(objectives.DATA,{'promote':meta}),patch.object(objectives,'localize',side_effect=lambda key:key),patch('journeys.prerequisite_targets',return_value=[]),patch.object(upgrades,'finish_snapshot',side_effect=lambda s,p:p):
     _,result=upgrades.run(s,dict(legendGoal='QUESTS',creditLimit=0),lambda _:None)
    self.assertEqual(s.calls,['PromoteUnit']);self.assertEqual(result['creditsSpent'],0)
    row=result['results'][0]
    self.assertEqual(row['questId'],'promote');self.assertEqual(row['questProgressVerified'],advance)
    self.assertEqual((row['questBefore'],row['questCurrent']),(4,5 if advance else 4))
    self.assertEqual(bool(result['error']),not advance)

if __name__=='__main__':unittest.main()
