import sys,unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
import journey_death_turns as native
from journey_death_turns import continue_dead_opening,round_cleanup_operations
from journey_lifecycle import TurnMachine
from journey_turns import ActionState,RoundState

class NativeDeathTurnTests(unittest.TestCase):
 def test_character_cleanup_retains_completed_dead_units_and_noncurrent_remove_flags(self):
  dead=SimpleNamespace(id='dead',health=0,unload_on_turn_end=True,remove_on_turn_end=False)
  other=SimpleNamespace(id='other',health=100,unload_on_turn_end=False,remove_on_turn_end=True)
  self.assertEqual(round_cleanup_operations(1,[dead,other],dead),dict(unload=[],remove=None))
 def test_ship_cleanup_unloads_flagged_units_before_current_removal(self):
  dead=SimpleNamespace(id='dead',health=0,unload_on_turn_end=True,remove_on_turn_end=True)
  other=SimpleNamespace(id='other',health=100,unload_on_turn_end=True,remove_on_turn_end=False)
  self.assertEqual(round_cleanup_operations(2,[dead,other],dead),dict(unload=['dead','other'],remove='dead'))
 def fixture(self):
  unit=SimpleNamespace(id='dead',health=0,speed_fill=1000,speed_overflow=1250)
  machine=TurnMachine('dead',last_unit='previous',next_state=37)
  actions={'dead':ActionState('dead',awaiting_opening=True)}
  return machine,unit,RoundState(),actions
 def test_native_state_writes_and_callbacks_precede_evaluation(self):
  machine,unit,round_state,actions=self.fixture();events=[]
  def snapshot(label):events.append((label,unit.speed_fill,unit.speed_overflow,round_state.move_started,machine.last_unit,actions['dead'].awaiting_opening))
  def evaluate():snapshot('evaluate');return 'evaluated'
  result=continue_dead_opening(machine,unit,round_state,actions,notify_speed=lambda u:snapshot('speed'),hide_messaging=lambda:snapshot('hide'),start_ability_view=lambda:snapshot('view'),evaluate=evaluate)
  self.assertEqual(result,'evaluated')
  self.assertEqual(events,[('speed',0,1250,False,'previous',True),('hide',0,0,True,'previous',True),('view',0,0,True,'previous',True),('evaluate',0,0,True,'dead',False)])
  self.assertEqual(machine.next_state,37) # caller consumes pending FSM state
 def test_evaluation_decides_continuation_instead_of_assumed_next_state(self):
  machine,unit,round_state,actions=self.fixture()
  def evaluate():machine.next_state=42
  continue_dead_opening(machine,unit,round_state,actions,notify_speed=lambda u:None,hide_messaging=lambda:None,start_ability_view=lambda:None,evaluate=evaluate)
  self.assertEqual(machine.next_state,42)
 def test_revived_or_duplicate_current_unit_remains_guarded(self):
  for health,current,awaiting in [(1,'dead',True),(0,'other',True),(0,'dead',False)]:
   machine,unit,round_state,actions=self.fixture();unit.health=health;machine.current_unit=current;actions['dead']=ActionState('dead',awaiting_opening=awaiting)
   with self.assertRaises(native.UnsupportedDeathTurn):continue_dead_opening(machine,unit,round_state,actions,notify_speed=lambda u:None,hide_messaging=lambda:None,start_ability_view=lambda:None,evaluate=lambda:None)
   self.assertEqual((unit.speed_fill,unit.speed_overflow,round_state.move_started),(1000,1250,False))

if __name__=='__main__':unittest.main()
