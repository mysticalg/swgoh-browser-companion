"""A deferred free continuation uses daily Arena work, never optional attempts.

These native catalogue/record fixtures run the real Smart daily dispatcher. The
battle and reward endpoints are offline saved-state adapters, not live combat.
"""
import copy,sys,tempfile,unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import activities,coliseum_free_resume as queue,smart
from protocol import field

NOW=1797200000;CODE='123456789';COLISEUM='daily_coliseum_battle_28'
ERA='daily_complete_squad_arena_battle_under_level_85'
EITHER='daily_complete_fleet_arena_battle_under_level_85'

class SavedDailyFixture:
 def __init__(self,arena_done=False):
  self.rows=[dict(id=COLISEUM,current=0,target=1,claimed=False),
   dict(id=ERA,current=int(arena_done),target=1,claimed=arena_done),
   dict(id=EITHER,current=int(arena_done),target=1,claimed=arena_done)]
  self.calls=[];self._initial={}
 def account(self,**kwargs):
  self._initial={21:[field(1,row['id'])+field(2,row['current'])+field(3,row['target'])+field(4,int(row['claimed']))+field(5,NOW+1000) for row in self.rows]}
  return dict(allyCode=CODE,name='Offline alt',level=75,serverTime=NOW,dailyResetAt=NOW+1000,dailyResetVerified=True,
    dailies=activities.daily_tasks(self._initial,NOW),energy=[],roster=[],currencies=[dict(type=2,quantity=100),dict(type=1,quantity=1000),dict(type=19,quantity=0),dict(type=14,quantity=0)])
 def rpc(self,*args,**kwargs):raise AssertionError('Unexpected native RPC in offline continuation')
 def completed(self,ids):
  for row in self.rows:
   if row['id'] in ids:row['current']=row['target']
 def good(self,*args,**kwargs):return self.account(),dict(results=[],crystalsSpent=0,error=None)
 def claim(self,*args,**kwargs):
  for row in self.rows:
   if row['current']>=row['target']:row['claimed']=True
  return self.good()
 def arena(self,session,payload,progress):
  self.calls.append(('era',copy.deepcopy(payload)));self.completed((ERA,EITHER))
  return self.account(),dict(results=[],battles=1,crystalsSpent=0,error=None)
 def coliseum(self,session,payload,progress):
  self.calls.append(('coliseum',copy.deepcopy(payload)));self.completed((COLISEUM,));return self.good()

class ResumeArenaDailyTests(unittest.TestCase):
 def run_continuation(self,arena_done=False):
  fixture=SavedDailyFixture(arena_done);folder=tempfile.TemporaryDirectory();self.addCleanup(folder.cleanup)
  with ExitStack() as scope:
   scope.enter_context(patch.object(queue,'_path',Path(folder.name)/'deferred.json'))
   scope.enter_context(patch.object(queue,'native_session',return_value=True))
   scope.enter_context(patch.object(queue.coliseum_roster,'status',return_value=dict(counterKnown=True,remaining=5,used=10,maxAttempts=15,resetAt=NOW+500)))
   scope.enter_context(patch('private_run_log.append'))
   scope.enter_context(patch('urllib.request.OpenerDirector.open',side_effect=AssertionError('No network allowed')))
   scope.enter_context(patch.object(smart.free_rewards,'claim_all_free',side_effect=fixture.claim))
   scope.enter_context(patch.object(smart.war,'automatic',side_effect=fixture.good))
   scope.enter_context(patch.object(smart.shop,'buy',side_effect=fixture.good))
   scope.enter_context(patch.object(smart.coliseum,'run',side_effect=fixture.coliseum))
   arena=scope.enter_context(patch.object(smart.era_arena,'run',side_effect=fixture.arena))
   optional=scope.enter_context(patch.object(smart.era_arena,'optional',side_effect=AssertionError('Optional Era attempts must not run')))
   normal=scope.enter_context(patch.object(smart.arena,'run',side_effect=AssertionError('Optional Arena attempts must not run')))
   real_run=smart.run;payloads=[]
   def observed(session,payload,progress):
    payloads.append(copy.deepcopy(payload));profile,result=real_run(session,payload,progress)
    # The fixture's newly read saved counters supply this offline final proof;
    # production native sessions obtain it from Smart's final reconciliation.
    result['finalDailyProof']=dict(verified=True,complete=all(row['claimed'] for row in profile['dailies']))
    return profile,result
   scope.enter_context(patch.object(smart,'run',side_effect=observed))
   queue.save({CODE:dict(questId=COLISEUM,nextRunAt=NOW,expiresAt=NOW+1000,status='dispatching')})
   profile,result=queue.run(fixture,{},lambda value:None)
   return fixture,profile,result,payloads,arena.call_count,optional.call_count,normal.call_count
 def test_pending_native_era_and_either_daily_use_one_daily_attempt_without_optional_steps(self):
  fixture,profile,result,payloads,arena_calls,optional_calls,normal_calls=self.run_continuation()
  self.assertEqual([row['description'] for row in profile['dailies'] if row['id'] in (ERA,EITHER)],['Finish 1 Era Arena battle','Finish 1 Era Arena or Fleet Arena battle'])
  self.assertEqual(payloads[0]['steps'],['free','dailies','galacticWar'])
  self.assertEqual(payloads[0]['crystalLimit'],0);self.assertFalse(payloads[0]['autoEnergyRefills']);self.assertFalse(payloads[0]['autoFarming']);self.assertFalse(payloads[0]['autoResources'])
  self.assertEqual(arena_calls,1);self.assertEqual([payload for kind,payload in fixture.calls if kind=='era'],[dict(maxBattles=1)])
  self.assertEqual((optional_calls,normal_calls),(0,0));self.assertEqual(result['crystalsSpent'],0)
  self.assertEqual(result['automaticDailyContinuationStatus'],'complete');self.assertTrue(all(row['claimed'] for row in profile['dailies']))
 def test_completed_native_arena_dailies_never_send_an_arena_attempt(self):
  fixture,profile,result,payloads,arena_calls,optional_calls,normal_calls=self.run_continuation(arena_done=True)
  self.assertEqual((arena_calls,optional_calls,normal_calls),(0,0,0))
  self.assertEqual(result['automaticDailyContinuationStatus'],'complete');self.assertEqual(result['crystalsSpent'],0)

if __name__=='__main__':unittest.main()
