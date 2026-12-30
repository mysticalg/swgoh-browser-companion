import copy,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import gac_attack_status as gac

def observed():
 return dict(identity=('account','event',3,2,2000,'opponent'),match=dict(targets=[dict(id='zone',defeated=0,remainingSquadRows=[dict(id='target',successfulDefends=0)])]),quests=dict(buff=dict(current=1,target=10,claimed=False)))

class AttackStatusTests(unittest.TestCase):
 def test_unchanged_and_disappearing_targets_do_not_confirm_attack(self):
  before=observed();after=copy.deepcopy(before)
  self.assertEqual(gac.compare(before,after)['status'],'unverified')
  after['match']['targets'][0]['remainingSquadRows']=[]
  self.assertEqual(gac.compare(before,after)['status'],'unverified')
 def test_native_loss_and_exact_saved_quest_delta_are_independent(self):
  before=observed();after=copy.deepcopy(before)
  after['match']['targets'][0]['remainingSquadRows'][0]['successfulDefends']=1
  after['quests']['buff']['current']=2
  result=gac.compare(before,after)
  self.assertEqual(result['status'],'attack verified');self.assertEqual(result['evidence'][0]['kind'],'opponent-successful-defends');self.assertEqual(result['questDeltas'][0]['delta'],1)
 def test_only_defeated_squad_increase_confirms_win(self):
  before=observed();after=copy.deepcopy(before)
  after['match']['targets'][0]['defeated']=1
  self.assertEqual(gac.compare(before,after)['evidence'][0]['kind'],'defeated-squads')
 def test_other_account_opponent_round_or_missing_match_cannot_verify(self):
  for n in range(6):
   before=observed();after=copy.deepcopy(before);value=list(after['identity']);value[n]='different';after['identity']=tuple(value)
   after['match']['targets'][0]['defeated']=1
   self.assertEqual(gac.compare(before,after)['status'],'unverified')
  self.assertEqual(gac.compare(observed(),None)['status'],'unverified')
 def test_explicit_native_defeated_status_and_player_score_prove_current_server_result(self):
  before=observed();after=copy.deepcopy(before);before['match']['score']=60;after['match']['score']=229
  before['match']['targets'][0]['returnedSquadStatuses']={'1':1,'2':0,'3':0}
  after['match']['targets'][0]['returnedSquadStatuses']={'1':0,'2':0,'3':1}
  result=gac.compare(before,after)
  self.assertEqual(result['outcome'],'win');self.assertEqual([e['delta'] for e in result['evidence']],[1,169])
  after['match']['targets'][0]['defeated']=1
  self.assertEqual(gac.compare(before,after)['evidence'][0]['delta'],1)
 def test_score_only_progress_does_not_invent_a_defeated_squad(self):
  before=observed();after=copy.deepcopy(before);before['match']['score']=0;after['match']['score']=5
  result=gac.compare(before,after);self.assertEqual(result['status'],'attack verified');self.assertIsNone(result['outcome'])
  self.assertEqual(result['evidence'],[dict(kind='player-score',before=0,current=5,delta=5)])
 def test_already_claimed_or_unchanged_quest_does_not_count(self):
  before=observed();before['quests']['buff']['claimed']=True
  self.assertEqual(gac.compare(before,copy.deepcopy(before))['questDeltas'],[])
 def test_quest_gain_does_not_invent_battle_result(self):
  before=observed();after=copy.deepcopy(before);after['quests']['buff']['current']=10
  result=gac.compare(before,after);self.assertEqual(result['status'],'unverified');self.assertEqual(result['questDeltas'][0]['delta'],9)
 def test_invalid_options_fail_before_any_snapshot(self):
  class Session:
   def account(self):raise AssertionError('No read allowed')
  for payload in ({'verify':False},{'verify':1},{'verify':True,'maxBattles':1},{'outcome':'win'}):
   with self.assertRaises(ValueError):gac.run(Session(),payload,lambda _:None)

if __name__=='__main__':unittest.main()
