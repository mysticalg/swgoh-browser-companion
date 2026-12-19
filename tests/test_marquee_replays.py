"""Marquee star upgrades and server-counter-driven repeat scheduling."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import events
from protocol import field,decode,first

PARENT=field(1,'EVENTS')+field(2,'MARQUEE')+field(3,'MOROFF_L80')+field(4,4)
IDENTIFIER=PARENT+field(5,'TIER01')
QUEST='questline_episode_era11_ep3_1792752863413_1792752863851_challenge'

class Session:
 def __init__(self,stars=5,quest_current=None,advance=True):
  self._initial={62:[field(1,IDENTIFIER)+field(2,stars)]}
  self.profile=dict(serverTime=1700000100,energy=[],roster=[],currencies=[])
  self.event={1:[field(1,'contracted-cannon')+field(12,2)+field(10,field(1,'instance')+field(2,1700000000000)+field(3,1700001000000)+field(7,PARENT))]}
  self.battles=0;self.finishes=0;self.advance=advance;self.current=quest_current
  self.save_quest()
 def save_quest(self):
  if self.current is not None:self._initial[21]=[field(1,QUEST)+field(2,self.current)+field(3,5)]
 def account(self):return self.profile
 def rpc(self,service,method,payload=b''):
  if method=='GetEvents':return self.event
  if method=='BattleStart':
   self.battles+=1;return {1:[field(1,123)+field(10,0)]}
  if method=='BattleFinish':
   self.finishes+=1
   assert first(decode(payload),11)==7
   self._initial[62]=[field(1,IDENTIFIER)+field(2,7)]
   if self.current is not None and self.advance:self.current=min(5,self.current+1);self.save_quest()
   return {}
  raise AssertionError(method)

class MarqueeReplaysTests(unittest.TestCase):
 def run_events(self,s,**kwargs):
  with patch.object(events,'event_squad',return_value=b''),patch.object(events,'claim_all_free',return_value=(s.profile,{})) as claim:
   value=events.run_events(s,**kwargs)
   if any(r.get('status') in ('completed','partial') for r in value[1]['results']):claim.assert_called_once_with(s)
   else:claim.assert_not_called()
   return value[1]
 def test_saved_one_star_non_grind_marquee_is_replayed_for_three_stars(self):
  s=Session();result=self.run_events(s)
  self.assertEqual(s.battles,1);self.assertTrue(result['results'][0]['threeStarComplete'])
  self.assertFalse(result['results'][0]['simReady'])
 def test_five_battles_quest_repeats_from_real_counter_updates_then_stops(self):
  s=Session(stars=7,quest_current=0);result=self.run_events(s)
  self.assertEqual((s.battles,s.current),(5,5))
  self.assertEqual([r['questProgress'][0]['current'] for r in result['results']],[1,2,3,4,5])
 def test_already_two_of_five_runs_only_remaining_three_battles(self):
  s=Session(stars=7,quest_current=2);self.run_events(s)
  self.assertEqual((s.battles,s.current),(3,5))
 def test_no_saved_quest_progress_does_not_consume_more_attempts(self):
  s=Session(stars=7,quest_current=2,advance=False);result=self.run_events(s)
  self.assertEqual((s.battles,s.current),(1,2));self.assertEqual(result['results'][0]['status'],'unverified')
 def test_repeat_respects_shared_maximum_battle_limit(self):
  s=Session(stars=7,quest_current=0);self.run_events(s,max_battles=2)
  self.assertEqual((s.battles,s.current),(2,2))
 def test_three_stars_without_pending_marquee_quest_is_not_replayed(self):
  s=Session(stars=7);self.run_events(s);self.assertEqual(s.battles,0)
 def test_explicit_marquee_action_filters_by_native_map(self):
  s=Session(quest_current=4)
  with patch.object(events,'event_squad',return_value=b''),patch.object(events,'claim_all_free',return_value=(s.profile,{})):
   events.run_marquee(s,{},lambda value:None)
  self.assertEqual((s.battles,s.current),(1,5))

if __name__=='__main__':unittest.main()
