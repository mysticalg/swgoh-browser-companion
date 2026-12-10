"""Native action-budget draw uses the fresh battle RNG stream."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_journey_combat import unit
import journey_combat as combat
from journey_rng import BattleRandomStreams,JavaRandom

class SeededTurnStartTests(unittest.TestCase):
 def test_selected_actor_action_count_is_drawn_from_battle_stream(self):
  actor=unit('actor');actor.action_count_min=actor.action_count_max=1
  runtime=combat.CombatRuntime([actor]);streams=BattleRandomStreams(*(JavaRandom(seed) for seed in (123,123,123,123,123)))
  runtime.native_random_streams=streams;runtime.native_rng=streams.battle
  runtime.round_state.started=True;runtime.round_state.selected_owner='actor'
  expected=JavaRandom(123);expected.next_int(1)
  ability_state=streams.player_ability.seed
  runtime.begin_seeded_turn('actor')
  self.assertEqual(runtime.native_rng.seed,expected.seed)
  self.assertEqual(runtime.native_random_streams.player_ability.seed,ability_state)
  self.assertEqual(runtime.action_states['actor'].maximum,1)
  draw=next(row for row in runtime.trace if row.get('kind')=='actionCount')
  self.assertEqual((draw['bound'],draw['roll']),(1,0))

 def test_rejects_an_unselected_actor_without_consuming_rng(self):
  actor=unit('actor');runtime=combat.CombatRuntime([actor]);rng=JavaRandom(5);runtime.native_rng=rng
  runtime.round_state.started=True;before=rng.seed
  with self.assertRaisesRegex(combat.UnsupportedCombat,'State30'):runtime.begin_seeded_turn('actor')
  self.assertEqual(rng.seed,before)

if __name__=='__main__':unittest.main()
