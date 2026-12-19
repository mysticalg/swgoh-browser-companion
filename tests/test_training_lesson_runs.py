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

class RejectedTrainingTests(unittest.TestCase):
 def test_reconciliation_requires_exact_unit_material_and_wallet_equality(self):
  import hashlib
  from protocol import decode
  import upgrades
  unit=field(1,'private-unit')+field(9,10)+field(10,100)
  initial={5:[field(1,unit)+field(5,field(1,'droid')+field(2,8))]}
  profile=dict(currencies=[dict(type=1,quantity=1000),dict(type=2,quantity=50)])
  rejection=dict(serverCode=32,kind='training',unitFingerprint=hashlib.sha256(b'private-unit').hexdigest(),beforeUnit=dict(level=10,xp=100),beforeCurrencies={'1':1000,'2':50},beforeMaterials={'droid':8})
  self.assertTrue(upgrades.rejected_training_unchanged(rejection,initial,profile))
  for changed in (dict(beforeUnit=dict(level=11,xp=100)),dict(beforeMaterials={'droid':9}),dict(beforeCurrencies={'1':999,'2':50}),dict(serverCode=5),dict(kind='star')):
   self.assertFalse(upgrades.rejected_training_unchanged(dict(rejection,**changed),initial,profile))
 def test_group_rejection_replans_without_retry_and_claims_completed_lesson(self):
  s=Session();s.current={'early':1};s.save();attempts=[]
  def plan(initial,profile,excluded=()):
   if s.current['early']>=7:return []
   base='ALT' if 'REY' in excluded else 'REY'
   return [dict(id='early',parentId='early',activity='Train 2 characters to level 7',target=7,requirements=[dict(base=base,kind='level',target=7)])]
  def train(session,payload,progress,requirements,**kwargs):
   base=requirements[0]['base'];attempts.append(base)
   if base=='REY':return s.account(),dict(creditsSpent=0,error='Rey training: server code 32',rejection=dict(serverCode=32,kind='training',base='REY',name='Rey'),results=[])
   s.current['early']=7;s.save();return s.account(),dict(creditsSpent=10,error=None,results=[])
  def claim(*args,**kwargs):s.claimed.add('early');s.save();return s.account(),dict(error=None,results=[])
  with patch.object(questtraining,'plans',side_effect=plan),patch.object(questtraining.upgrades,'quotes',return_value=[dict(kind='training',credits=10)]),patch.object(questtraining.upgrades,'run',side_effect=train),patch.object(questtraining.upgrades,'rejected_training_unchanged',return_value=True),patch.object(questtraining.objectives,'run',side_effect=claim):
   _,result=questtraining.run(s,dict(creditLimit=20,maxLessons=1),lambda _:None)
  self.assertEqual(attempts,['REY','ALT']);self.assertIsNone(result['error']);self.assertEqual(result['completed'],1);self.assertEqual(result['creditsSpent'],10);self.assertIn('early',s.claimed)
 def test_named_objective_and_uncertain_reconciliation_stop(self):
  for generic,reconciled,code in ((False,True,32),(True,False,32),(True,True,5)):
   s=Session();calls=[]
   description='Train 2 characters to level 7' if generic else 'Train Rey to level 7'
   lesson=dict(id='early',activity=description,current=1,target=7,requirements=[])
   rejected=dict(creditsSpent=0,error='rejected',results=[],rejection=dict(serverCode=code,kind='training',base='REY',name='Rey'))
   with patch.object(questtraining,'plans',return_value=[lesson]),patch.object(questtraining.upgrades,'quotes',return_value=[dict(kind='training',credits=10)]),patch.object(questtraining.upgrades,'run',return_value=(s.account(),rejected)) as train,patch.object(questtraining.upgrades,'rejected_training_unchanged',return_value=reconciled),patch.object(questtraining.objectives,'run') as claim:
    _,result=questtraining.run(s,dict(creditLimit=20),lambda _:None)
   self.assertEqual(train.call_count,1);claim.assert_not_called();self.assertTrue(result['error'])

class TrainingRejectionLimitTests(unittest.TestCase):
 def test_three_distinct_record_failures_are_bounded(self):
  s=Session();attempts=[]
  def plan(initial,profile,excluded=()):
   base=next(x for x in ('A','B','C','D') if x not in excluded)
   return [dict(id='early',activity='Train 2 characters to level 7',current=1,target=7,requirements=[dict(base=base)])]
  def train(session,payload,progress,requirements,**kwargs):
   base=requirements[0]['base'];attempts.append(base)
   return s.account(),dict(creditsSpent=0,error='code 32',results=[],rejection=dict(serverCode=32,kind='training',base=base,name=base))
  with patch.object(questtraining,'plans',side_effect=plan),patch.object(questtraining.upgrades,'quotes',return_value=[dict(kind='training',credits=10)]),patch.object(questtraining.upgrades,'run',side_effect=train),patch.object(questtraining.upgrades,'rejected_training_unchanged',return_value=True):
   _,result=questtraining.run(s,dict(creditLimit=100),lambda _:None)
  self.assertEqual(attempts,['A','B','C']);self.assertIn('Three training candidates',result['error']);self.assertEqual(result['creditsSpent'],0)
 def test_rejected_upgrade_names_candidate_and_retains_no_raw_unit_id(self):
  import upgrades
  from protocol import RpcError
  s=Session();s._initial={5:[field(1,field(1,'private-unit-id')+field(9,1)+field(10,0))+field(5,field(1,'droid')+field(2,5))]}
  quote=dict(base='REY',name='Rey',unitId='private-unit-id',kind='training',target=7,credits=10,materials=[dict(id='droid',quantity=1)],equipment=[])
  s.rpc=lambda *args:(_ for _ in ()).throw(RpcError(32))
  with patch.object(upgrades,'quotes',return_value=[quote]):
   _,result=upgrades.run(s,dict(legendGoal='QUESTS',creditLimit=100),lambda _:None,requirements=[],enrich_result=False)
  self.assertIn('Rey training to level 7',result['error']);self.assertEqual(result['rejection']['serverCode'],32)
  self.assertNotIn('private-unit-id',str(result));self.assertEqual(result['creditsSpent'],0)

class TrainingCandidateSelectionTests(unittest.TestCase):
 def test_already_qualified_excluded_members_still_count_toward_group(self):
  import objectives,events
  initial={21:[field(1,'group')+field(3,2)]}
  profile=dict(serverTime=1,level=20,roster=[dict(definition='A',level=14),dict(definition='B',level=10),dict(definition='C',level=1)])
  meta=dict(descKey='Train 2 characters to level 14',task=[])
  with patch.dict(objectives.DATA,{'group':meta}),patch.object(objectives,'localize',side_effect=lambda k:k),patch.dict(events.UNITS,{b:dict(type=1,categories=[]) for b in ('A','B','C')}):
   rows=objectives.upgrade_targets(initial,profile,include_journeys=False,exclude_training_bases={'A','B'})
  self.assertEqual({r['base'] for r in rows},{'C'})

if __name__=='__main__':unittest.main()
