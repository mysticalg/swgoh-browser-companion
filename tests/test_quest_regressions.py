import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import questcombat,questcomplete,events
from protocol import field
from test_events import fixture

def quest(description,current,target,id='q'):
 return dict(id=id,description=description,current=current,target=target,claimed=False,ready=False,shardRequirements=[],tasks=[])

class QuestRegressions(unittest.TestCase):
 def test_concrete_objectives_are_recognized_and_real_combat_is_required(self):
  descriptions=['Gain Offense Up 100 times','Attempt to inflict Target Lock 100 times','Attempt to inflict Armor Shred 50 times','Defeat 10 enemies with Rebel Fighters','Complete Tier 1 of the THE LAST STAND Marquee Event','Complete 5 Marquee battles','Slice a Rarity 5 Tier D mod to Tier C']
  q=[quest(d,0,100,str(i)) for i,d in enumerate(descriptions)]
  with patch.object(questcombat,'overview',return_value=q):rows=questcombat.conditions({},dict(serverTime=1,roster=[]))
  self.assertEqual(len(rows),7);self.assertEqual([r['kind'] for r in rows],['buff-gain','effect-attempt','effect-attempt','kills','marquee-tier','marquee','mod-slice'])
  self.assertTrue(all(not r['available'] and r['reason'] for r in rows))
  self.assertTrue(all(r['serverCounterVerification'] and not r['combatSimulationSupported'] for r in rows))
  self.assertEqual(rows[0]['executionMode'],'official-game-combat');self.assertEqual(rows[4]['executionMode'],'server-sim-eligibility-check');self.assertEqual(rows[6]['executionMode'],'manual-mod-slicing')
 def test_anniversary_nested_counters_and_kx_category_are_preserved(self):
  q=quest('Anniversary',0,1)
  q['tasks']=[quest('Win 10 battles with any KX-series Droid in your squad',3,10,'kx'),quest('Win 10 battles with any Rebel Admiral in squad',7,10,'admiral'),quest('Win 10 battles with any Rebel trooper in your squad (any Cassian, Bistan, Cinta, Drogan, Pao, Vel, Hoth Rebel Scout/Soldier, or Scarif Rebel Pathfinder)',3,10,'trooper')]
  roster=[dict(definition=b) for b in ('K2SO','ADMIRALACKBAR','CASSIANANDOR')]
  with patch.object(questcombat,'overview',return_value=[q]):rows=questcombat.conditions({62:[]},dict(serverTime=1,roster=roster))
  self.assertEqual([r['remaining'] for r in rows],[7,3,7]);self.assertEqual(rows[0]['category'],'affiliation_KX_droid');self.assertEqual(rows[0]['base'],'K2SO')
  self.assertTrue(all(r['eligible'] and not r['available'] and r['hasClearedCampaign'] is False for r in rows))
 def marquee_session(self,advance):
  class Session:
   def __init__(self):
    self._initial,self.event,self.profile=fixture();self.sims=0;self.counter=2
    self.event[1]=[field(1,'EVENT_MARQUEE_SAMPLE')+self.event[1][0][len(field(1,'event')):]]
   def account(self):return self.profile
   def rpc(self,service,method,payload=b''):
    if method=='GetEvents':return self.event
    if method!='RedeemGrindTicketsMulti':raise AssertionError('No live combat or other action allowed')
    self.sims+=1
    if advance:self.counter+=1
    return {2:[field(1,field(1,field(1,1)+field(2,50)))]}
  return Session()
 def test_marquee_repeats_battles_only_while_fresh_quest_counter_advances(self):
  for advance,expected in ((True,3),(False,1)):
   s=self.marquee_session(advance)
   with patch.object(events,'marquee_counters',side_effect=lambda *a:{'m':(s.counter,5)}),patch.object(events,'attempt_usage',return_value=None),patch.object(events,'claim_all_free') as claims:
    events.run_events(s,event_filter=lambda row:events.is_marquee(row) and events.marquee_needed(s._initial,1),claim_rewards=False)
   self.assertEqual(s.sims,expected);claims.assert_not_called()
 def test_incomplete_final_counters_never_report_complete(self):
  class Session:
   _initial={}
   def account(self):return dict(serverTime=1,roster=[],currencies=[])
  s=Session();q=quest('Complete 5 Marquee battles',2,5);empty=(s.account(),dict(results=[]))
  with patch.object(questcomplete.objectives,'overview',return_value=[q]),patch.object(questcomplete.objectives,'run',return_value=empty),patch.object(questcomplete.questcombat,'run',return_value=empty),patch.object(questcomplete.events,'run_events',return_value=empty):
   _,result=questcomplete.run(s,{},lambda _:None)
  self.assertFalse(result['complete']);self.assertEqual(result['remaining'][0]['current'],2)
if __name__=='__main__':unittest.main()
