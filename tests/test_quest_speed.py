import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from protocol import field
import questcombat,questcomplete,objectives,grand_arena_quests

class QuestSpeedTests(unittest.TestCase):
 def test_passive_energy_regeneration_is_not_quest_progress(self):
  with patch.object(questcomplete.objectives,'overview',return_value=[]):
   self.assertEqual(questcomplete.signature({},dict(serverTime=1,energy=[dict(type=3,current=1)])),questcomplete.signature({},dict(serverTime=2,energy=[dict(type=3,current=2)])))
 def rows(self):
  units=[b for b,m in questcombat.DATA['units'].items() if 'alignment_light' in m['categories']][:2]
  return [dict(id=str(i),base=b,kind='squad-win',available=True,description='Win with '+b,current=0,target=1,remaining=1,category='selftag_'+b.lower()) for i,b in enumerate(units)]
 def test_shared_battle_verifies_each_objective_independently(self):
  rows=self.rows()
  class Session:
   _initial={};calls=[]
   def account(self):return dict(serverTime=1,roster=[])
   def rpc(self,service,method,payload):
    self.calls.append(method)
    if method=='BattleStart':return {1:[field(1,1)+field(10,1)]}
    # Only the first goal advances. The second must stay incomplete.
    self._initial={21:[field(1,'0')+field(2,1)+field(3,1),field(1,'1')+field(2,0)+field(3,1)]};return {}
  session=Session();plan=dict(identifier=b'',squad=b'',id='mission')
  # This fixture tests campaign sharing. GAC admission has its own native
  # status tests; it must not consume this campaign-only conditions sequence.
  with patch.object(grand_arena_quests,'pending',return_value=[]),patch.object(questcombat,'conditions',side_effect=[rows,[]]),patch.object(questcombat,'battle_plan',return_value=plan):
   _,r=questcombat.run(session,dict(maxBattles=1),lambda _:None)
  self.assertEqual(session.calls,['BattleStart','BattleFinish'])
  self.assertEqual([v['status'] for v in r['results']],['progress verified','no quest progress'])
  self.assertTrue(all(v['sharedBattle'] for v in r['results']))
 def test_shared_targets_exclude_locked_and_opposing_alignment(self):
  rows=self.rows();dark=next(b for b,m in questcombat.DATA['units'].items() if 'alignment_dark' in m['categories'])
  rows.extend([dict(rows[1],base=dark),dict(rows[1],available=False)])
  self.assertEqual(len(questcombat.shared_targets(rows[0],rows)),2)
 def test_quest_claim_scope_excludes_unrelated_store_and_calendars(self):
  profile=dict(serverTime=1)
  with patch.object(objectives,'claim_all_free',return_value=(profile,{})) as claims,patch.object(objectives,'overview',return_value=[]):
   objectives.run(type('Session',(),{'_initial':{}})(),{},lambda _:None,enrich_result=False)
  self.assertEqual(claims.call_args.kwargs,dict(categories={'Completed objectives','Quest headline rewards'},enrich_result=False))
 def test_complete_defers_dashboard_until_the_end(self):
  class Session:
   _initial={}
   def account(self):return dict(serverTime=1,currencies=[],roster=[])
  session=Session();empty=(session.account(),dict(results=[]))
  with patch.object(questcomplete.objectives,'overview',return_value=[]),patch.object(questcomplete.objectives,'run',return_value=empty) as claims,patch.object(questcomplete.questcombat,'run',return_value=empty) as combat,patch.object(questcomplete.smart,'run',return_value=empty),patch.object(questcomplete,'finish_snapshot',side_effect=lambda s,p:p) as finish:
   questcomplete.run(session,{},lambda _:None)
  finish.assert_called_once();self.assertTrue(all(not c.kwargs['enrich_result'] for c in claims.call_args_list));self.assertFalse(combat.call_args.kwargs['enrich_result'])

if __name__=='__main__':unittest.main()
