import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questcombat as q
from protocol import field

class RepeatBatchTests(unittest.TestCase):
 def test_first_battle_then_five_repeats_use_two_verification_reads(self):
  class Session:
   _initial={};value=0;stored=30;snapshots=0;calls=[]
   def account(self):
    self.snapshots+=1
    return dict(serverTime=1,roster=[],energy=[dict(type=1,current=self.stored)])
   def rpc(self,service,method,payload):
    self.calls.append(method)
    if method=='BattleStart':return {1:[field(1,1)+field(10,1)]}
    self.value+=1;self.stored-=2
    self._initial={21:[field(1,'quest')+field(2,self.value)+field(3,6)]}
    return {}
  session=Session()
  def conditions(initial,profile):
   return [] if session.value>=6 else [dict(id='quest',description='Win with Echo',kind='squad-win',available=True,base='BADBATCHECHO',requiredBases=['BADBATCHECHO'],category='selftag_badbatchecho',current=session.value,target=6,remaining=6-session.value)]
  plan=dict(id='mission',identifier=b'',squad=b'team',cost=2,energyType=1)
  with patch.object(q,'conditions',side_effect=conditions),patch.object(q,'battle_plan',return_value=plan),patch.object(q,'combined_stats',return_value=b''):
   _,result=q.run(session,dict(maxBattles=6),lambda _:None,enrich_result=False)
  self.assertEqual(result['battles'],6)
  self.assertEqual(session.snapshots,3) # initial + first battle + repeat batch
  self.assertEqual([r['batchBattles'] for r in result['results']],[1,5])
  self.assertEqual([r['current'] for r in result['results']],[1,6])
  self.assertIsNone(result['error'])
 def test_interrupted_repeat_batch_refreshes_completed_receipts_and_stops(self):
  class Session:
   _initial={};value=0;reads=0;starts=0
   def account(self):
    self.reads+=1
    return dict(serverTime=1,roster=[],energy=[dict(type=1,current=100)])
   def rpc(self,service,method,payload):
    if method=='BattleStart':
     self.starts+=1
     if self.starts==3:raise RuntimeError('test entry failure')
     return {1:[field(1,1)+field(10,1)]}
    self.value+=1;self._initial={21:[field(1,'quest')+field(2,self.value)+field(3,10)]};return {}
  session=Session()
  def conditions(initial,profile):return [dict(id='quest',description='Win with Echo',kind='squad-win',available=True,base='BADBATCHECHO',category='selftag_badbatchecho',current=session.value,target=10,remaining=10-session.value)]
  plan=dict(id='mission',identifier=b'',squad=b'team',cost=2,energyType=1)
  with patch.object(q,'conditions',side_effect=conditions),patch.object(q,'battle_plan',return_value=plan),patch.object(q,'combined_stats',return_value=b''):
   _,result=q.run(session,dict(maxBattles=10),lambda _:None,enrich_result=False)
  self.assertEqual(session.starts,3)
  self.assertEqual(session.value,2)
  self.assertEqual(session.reads,3)
  self.assertTrue(result['error'])
  self.assertEqual(result['results'][-1]['status'],'battle-unconfirmed')

 def test_batch_limits_and_every_shared_objective_must_be_proven(self):
  plan=dict(id='route',squad=b'team',cost=10)
  targets=[dict(id='a',remaining=100),dict(id='b',remaining=3)]
  yields={('a','route',b'team'):10,('b','route',b'team'):1}
  self.assertEqual(q.verified_repeat_count(targets,plan,yields,100,20),3)
  self.assertEqual(q.verified_repeat_count(targets,plan,yields,20,20),2)
  self.assertEqual(q.verified_repeat_count(targets,plan,yields,100,2),2)
  self.assertEqual(q.verified_repeat_count(targets,dict(plan,squad=b'other'),yields,100,20),1)
  del yields['b','route',b'team']
  self.assertEqual(q.verified_repeat_count(targets,plan,yields,100,20),1)

if __name__=='__main__':unittest.main()
