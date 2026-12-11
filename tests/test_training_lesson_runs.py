import copy,sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questtraining
from protocol import field

class Session:
 def __init__(self):
  self.current={'early':1,'late':1};self.claimed=set();self.order=[]
  self.profile=dict(serverTime=1,level=36,roster=[dict(definition='REY',level=1)],currencies=[dict(type=1,quantity=1000),dict(type=2,quantity=150)])
  self.save()
 def save(self):self._initial={21:[field(1,k)+field(2,v)+field(3,7 if k=='early' else 17)+field(4,int(k in self.claimed)) for k,v in self.current.items()]}
 def account(self):return copy.deepcopy(self.profile)

def rows(s):
 return [dict(id=k,parentId=k,activity=f'Train Rey (Scavenger) to Level {n}',current=s.current[k],target=n,requirements=[dict(base='REY',name='Rey',kind='level',target=n)]) for k,n in (('early',7),('late',17)) if s.current[k]<n]

class TrainingLessonRunTests(unittest.TestCase):
 def run_fake(self,s,budget=100,advance=True):
  def train(session,payload,progress,requirements,**kwargs):
   target=requirements[0]['target'];s.order.append(('train',target,payload['creditLimit']));s.profile['currencies'][0]['quantity']-=10
   if advance:s.current['early']=max(s.current['early'],target);s.current['late']=max(s.current['late'],target)
   s.save();return s.account(),dict(creditsSpent=10,results=[dict(status='upgraded')],error=None)
  def claim(*args,**kwargs):
   s.order.append(('claim',));s.claimed.update(k for k,n in (('early',7),('late',17)) if s.current[k]>=n);s.save()
   return s.account(),dict(results=[],rewards=[dict(category='Currencies',id='1',name='Credits',quantity=5)],rewardReceipts=1,error=None)
  with patch.object(questtraining,'plans',side_effect=lambda *args:rows(s)),patch.object(questtraining.upgrades,'quotes',return_value=[dict(kind='training',credits=10)]),patch.object(questtraining.upgrades,'run',side_effect=train),patch.object(questtraining.objectives,'run',side_effect=claim):return questtraining.run(s,dict(creditLimit=budget),lambda _:None)
 def test_claims_short_lesson_before_training_to_later_target_with_one_shared_credit_cap(self):
  s=Session();_,r=self.run_fake(s)
  self.assertEqual(s.order,[('train',7,100),('claim',),('train',17,90),('claim',)])
  self.assertEqual(r['completed'],2);self.assertEqual(r['creditsSpent'],20);self.assertEqual(r['crystalsSpent'],0)
  self.assertEqual(r['rewardReceipts'],2);self.assertEqual(r['rewards'][0]['quantity'],10)
 def test_credit_limit_prevents_second_lesson_and_zero_never_trains(self):
  s=Session();_,r=self.run_fake(s,budget=10);self.assertEqual(len([x for x in s.order if x[0]=='train']),1);self.assertEqual(r['creditsSpent'],10)
  s=Session();self.run_fake(s,budget=0);self.assertEqual(s.order,[])
 def test_unchanged_native_counter_stops_without_claim_or_retry(self):
  s=Session();_,r=self.run_fake(s,advance=False)
  self.assertIsNotNone(r['error']);self.assertEqual(s.order,[('train',7,100)]);self.assertEqual(r['completed'],0)
 def test_native_named_lesson_planner_uses_link_and_rejects_player_level_locks(self):
  s=Session();parent=dict(id='parent',description='Train Rey (Scavenger) to Level 17',current=0,target=1,tasks=[dict(id='early',description='Train Rey (Scavenger) to Level 17',current=1,target=17)])
  targets=[dict(base='REY',kind='level',target=17,name='Rey')]
  with patch.object(questtraining.objectives,'overview',return_value=[parent]),patch.object(questtraining.objectives,'upgrade_targets',return_value=targets):
   self.assertEqual(questtraining.plans(s._initial,s.profile)[0]['id'],'early')
   s.profile['level']=10;self.assertEqual(questtraining.plans(s._initial,s.profile),[])
 def test_gated_or_multi_task_lessons_do_not_spend(self):
  s=Session();base=dict(id='q',description='Train Rey (Scavenger) to Level 17',current=0,target=17)
  for flag in ('claimed','ready','passGated','claimBlocked','shardRequirements'):
   with patch.object(questtraining.objectives,'overview',return_value=[dict(base,**{flag:True})]):self.assertEqual(questtraining.plans(s._initial,s.profile),[])

if __name__=='__main__':unittest.main()
