import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field,decode,first
import era_arena
NOW=1700000000
def initial(used=1):
 return {33:[field(1,'ERAARENA')+field(2,used)+field(4,(NOW+1000)*1000)+field(5,1)],84:[field(1,'test')],87:[field(4,field(7,600)+field(8,10))]}
class EraArenaTests(unittest.TestCase):
 def test_native_cap_scope_and_expiry(self):
  status=era_arena.status(initial(4),NOW);self.assertEqual(status['remaining'],1);self.assertTrue(status['counterKnown'])
  self.assertEqual(era_arena.status(initial(5),NOW)['remaining'],0)
  self.assertEqual(era_arena.status(initial(5),NOW+1001)['remaining'],5)
 def test_invalid_maximum_never_touches_session(self):
  for maximum in [True,0,6,-1]:
   with self.assertRaises(ValueError):era_arena.run(None,dict(maxBattles=maximum),lambda _:None)
 def test_exhausted_attempts_and_short_cooldown_have_distinct_retry_times(self):
  for used,cooldown,fragment,retry in ((5,NOW+10,'daily server reset',NOW+1000),(1,NOW+10,'cooldown',NOW+10)):
   class Session:
    _initial=initial(used)
    def account(self):return dict(serverTime=NOW,currencies=[],roster=[])
    def rpc(self,*args):raise AssertionError('A blocked Arena must not request a battle or matchmaking')
   s=Session();s._initial[31]=[field(1,'ERAARENA')+field(2,cooldown*1000)]
   with patch.dict(era_arena.ERAS,{'test':dict(start=0,end=(NOW+1000)*1000)}):_,result=era_arena.run(s,{},lambda _:None)
   self.assertIn(fragment,result['results'][0]['reason']);self.assertEqual(result['results'][0]['retryAt'],retry)
 def run_fake(self,victory=True,consume=True):
  class Session:
   _initial=initial();calls=[]
   def account(self):return dict(serverTime=NOW,currencies=[],roster=[])
   def rpc(self,service,method,payload=b''):
    self.calls.append(method)
    if method=='EraArenaMatchmaking':
     self.reroll=first(decode(payload),1);return {1:[field(1,field(1,'opponent')+field(19,1))]}
    if method=='BattleStart':self.battleType=first(decode(payload),7);return {1:[field(1,123)+field(10,0)]}
    if method=='BattleFinish':self._initial=initial(2 if consume else 1);return {27:[field(7,20)+field(8,10 if victory else 0)]}
    raise AssertionError(method)
  s=Session()
  with patch.dict(era_arena.ERAS,{'test':dict(start=0,end=(NOW+1000)*1000)}),patch.object(era_arena,'team',return_value=b'squad'):
   _,r=era_arena.run(s,dict(maxBattles=5 if not consume or not victory else 1),lambda _:None)
  return s,r
 def test_native_battle_type_and_verified_victory(self):
  s,r=self.run_fake();self.assertEqual(s.battleType,12);self.assertEqual(s.reroll,0)
  self.assertEqual(s.calls,['EraArenaMatchmaking','BattleStart','BattleFinish']);self.assertEqual(r['results'][0]['status'],'victory verified')
 def test_era_arena_reconciles_quest_counter_after_native_win(self):
  before=[dict(id='era-quest',description='Win 2 Era Arena Battles',current=0,target=2,claimed=False)]
  after=[dict(id='era-quest',description='Win 2 Era Arena Battles',current=1,target=2,claimed=False)]
  with patch.object(era_arena,'_quest_rows',side_effect=[before,after]):
   _,r=self.run_fake()
  row=r['results'][0];self.assertEqual(row['questStatus'],'progress verified');self.assertEqual(row['questProgress'][0]['delta'],1)
 def test_attempt_points_alone_do_not_verify_a_victory(self):
  s,r=self.run_fake(victory=False);self.assertTrue(r['error']);self.assertEqual(s.calls.count('BattleStart'),1)
 def test_no_repeat_without_fresh_attempt_consumption(self):
  s,r=self.run_fake(consume=False);self.assertEqual(s.calls.count('BattleStart'),1);self.assertEqual(r['results'][-1]['status'],'stopped')
if __name__=='__main__':unittest.main()
