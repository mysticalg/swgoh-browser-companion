import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import arena
from protocol import field,decode,first,RpcError


class Session:
 def __init__(self,description='Win a Squad Arena or Fleet Arena battle'):
  self._initial={1:[b'self']};self.current=0;self.ranks={1:100,2:100};self.calls=[];self.description=description;self.wins=[]
  self.profile=dict(serverTime=1,currencies=[],energy=[dict(type=2,current=5),dict(type=4,current=5)])
 def account(self):return self.profile
 def quests(self,*args,**kwargs):return [dict(id='quest',description=self.description,current=self.current,target=1,claimed=False)]
 def rpc(self,service,method,payload=b''):
  self.calls.append((service,method,payload))
  if method=='GetPlayerArenaProfile':return {5:[field(1,mode)+field(2,rank)+field(3,field(4,mode)) for mode,rank in self.ranks.items()]}
  if method=='FindPlayer':return {1:[field(1,'opponent')]}
  raise AssertionError(method)
 def win(self,session,payload,battle_type,**kwargs):
  mode=first(decode(first(decode(payload),4)),4);self.ranks[mode]-=10;self.current+=1;self.wins.append(mode)
  return None,{}


class ArenaQuestRouteTests(unittest.TestCase):
 def test_combined_quest_uses_only_one_needed_battle_and_skips_remaining_mode(self):
  session=Session()
  with patch.object(arena.objectives,'overview',side_effect=session.quests),patch.object(arena,'enter_and_report_win',side_effect=session.win):
   _,result=arena.run(session,dict(questOnly=True),lambda _:None)
  self.assertIsNone(result['error']);self.assertEqual(session.wins,[1])
  self.assertEqual(sum(method=='FindPlayer' for _,method,_ in session.calls),1)
  self.assertEqual(next(row for row in result['results'] if row['activity']=='Squad Arena quest counters')['progress'][0]['current'],1)

 def test_fleet_specific_quest_does_not_send_squad_arena_requests(self):
  session=Session('Attempt a Fleet Arena battle')
  with patch.object(arena.objectives,'overview',side_effect=session.quests),patch.object(arena,'enter_and_report_win',side_effect=session.win):
   arena.run(session,dict(questOnly=True),lambda _:None)
  self.assertEqual(session.wins,[2])
  self.assertEqual([first(decode(payload),4) for _,method,payload in session.calls if method=='FindPlayer'],[2])

 def test_completed_unrelated_and_pass_gated_quests_make_no_arena_calls(self):
  for rows in [[],[dict(id='done',description='Win a Squad Arena or Fleet Arena battle',current=1,target=1)], [dict(id='pass',description='Win a Squad Arena or Fleet Arena battle',current=0,target=1,passGated=True)]]:
   session=Session()
   with patch.object(arena.objectives,'overview',return_value=rows):
    _,result=arena.run(session,dict(questOnly=True),lambda _:None)
   self.assertEqual(session.calls,[]);self.assertEqual(result['results'],[])

 def test_rejected_mode_is_deferred_only_for_its_parent_run(self):
  session=Session('Win a Squad Arena battle')
  with patch.object(arena.objectives,'overview',side_effect=session.quests),patch.object(arena,'enter_and_report_win',side_effect=RpcError(4)) as battle:
   with patch.object(arena.job_control,'current',return_value=dict(id='first')):
    arena.run(session,dict(questOnly=True),lambda _:None);calls=len(session.calls)
    self.assertFalse(arena.quest_run_needed(session,session.profile))
    arena.run(session,dict(questOnly=True),lambda _:None)
    self.assertEqual(len(session.calls),calls);self.assertEqual(battle.call_count,1)
   with patch.object(arena.job_control,'current',return_value=dict(id='next')):
    self.assertTrue(arena.quest_run_needed(session,session.profile))
    arena.run(session,dict(questOnly=True),lambda _:None)
   self.assertEqual(battle.call_count,2)

 def test_missing_saved_squad_is_not_queried_again_during_same_run(self):
  session=Session('Win a Squad Arena battle')
  with patch.object(arena.objectives,'overview',side_effect=session.quests),patch.object(arena.job_control,'current',return_value=dict(id='same')),patch.object(session,'rpc',return_value={5:[field(1,1)+field(2,100)]}) as rpc:
   arena.run(session,dict(questOnly=True),lambda _:None)
   arena.run(session,dict(questOnly=True),lambda _:None)
   self.assertEqual(rpc.call_count,1)

 def test_no_free_attempts_do_not_schedule_or_purchase(self):
  session=Session();session.profile['energy']=[]
  with patch.object(arena.objectives,'overview',side_effect=session.quests):
   self.assertFalse(arena.quest_run_needed(session,session.profile))
   arena.run(session,dict(questOnly=True),lambda _:None)
  self.assertEqual(session.calls,[])

 def test_saved_quest_progress_does_not_require_a_rank_improvement(self):
  session=Session('Attempt a Squad Arena battle')
  def attempted(*args,**kwargs):session.current+=1;return None,{}
  with patch.object(arena.objectives,'overview',side_effect=session.quests),patch.object(arena,'enter_and_report_win',side_effect=attempted):
   _,result=arena.run(session,dict(questOnly=True),lambda _:None)
  self.assertIsNone(result['error'])
  self.assertEqual(result['results'][0]['status'],'quest progress verified')
  self.assertEqual(result['results'][0]['rankBefore'],result['results'][0]['rankAfter'])

 def test_quest_only_requires_boolean_option(self):
  with self.assertRaises(ValueError):arena.run(None,dict(questOnly=1),lambda _:None)


if __name__=='__main__':unittest.main()
