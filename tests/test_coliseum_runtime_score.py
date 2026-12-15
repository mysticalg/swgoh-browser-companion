"""Executed native damage callbacks feed the actual Coliseum points graph."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
import importlib
import sys
import unittest
from test_journey_combat import unit,allow,hit
import journey_combat as combat
from journey_lifecycle import TurnMachine
from coliseum_battle_score import ScoreAccumulator
from protocol import field,decode,first,text

MISSION=dict(campaign='ERA',map='COLISEUM',node='DRYAX',difficulty=4,mission='DIFF01')
ENTRY=field(1,10)+field(4,field(3,'1'))
EPSILON=1.401298464324817e-45


class RuntimeScore(unittest.TestCase):
 def test_retained_accumulator_can_configure_runtime_after_idle_reload(self):
  runtime=self.fixture();runtime._emit(13,'boss',associated='player')
  score=runtime.native_coliseum_score
  self.assertEqual(score.points,500)
  importlib.reload(sys.modules[ScoreAccumulator.__module__])
  runtime.configure_native_squad_blackboards(epsilon=EPSILON,score=score,encounter_id='1')
  self.assertIs(runtime.native_coliseum_score,score)
  self.assertEqual(score.points,500)
  copy=deepcopy(score)
  runtime.configure_native_squad_blackboards(epsilon=EPSILON,score=copy,encounter_id='1')
  self.assertIsInstance(copy,ScoreAccumulator)
  self.assertEqual(copy.serialize(ENTRY),score.serialize(ENTRY))

 def fixture(self):
  player=unit('player')
  boss=unit('boss','opponent',health=9500)
  boss.categories={'coliseum_boss'};boss.squad_role=2
  runtime=combat.CombatRuntime([player,boss],combat.catalogue())
  runtime.turn_machine=TurnMachine(None);runtime.turn_machine.status=1
  runtime.configure_native_blackboards({'player':{},'boss':{}},epsilon=EPSILON)
  runtime.configure_native_squad_blackboards(epsilon=EPSILON,score=ScoreAccumulator(MISSION,ENTRY),encounter_id='1')
  runtime.install_script(dict(effectRefs=['uniqueability_coliseumboss01_points_increase_handler']),'boss')
  return runtime

 def test_native_received_damage_callback_derives_missing_health_score(self):
  runtime=self.fixture()
  self.assertIsNone(runtime.native_coliseum_score.points)
  runtime._emit(13,'boss',associated='player')
  self.assertEqual(runtime.native_squad_blackboards.values['player']['coliseum_point_source'],500)
  self.assertEqual(runtime.native_coliseum_score.points,500)
  request=decode(runtime.native_coliseum_score.serialize(ENTRY))
  points=decode(first(request,12))
  self.assertEqual((text(points,1),first(points,2)),('1',500))
  self.assertFalse(runtime.full_encounter_ready)

 def test_source_graph_applies_after_a_real_committed_basic_attack(self):
  runtime=self.fixture();runtime.units['boss'].health=10000
  player=runtime.units['player'];player.protection=0
  allow(player,'basicability_zaalbar',5)
  # Make the source unit identity/category explicit. This isolates the damage
  # and points checkpoints. It does not claim the rest of Dryax is implemented.
  decisions=[hit('basicability_zaalbar_damage_u06','boss')]
  runtime.turn_machine=None
  # The component's attack path does not own an encounter FSM. Retain an
  # actual in-progress status via its configured checkpoint for this fixture.
  runtime.turn_machine=TurnMachine(None);runtime.turn_machine.status=1
  runtime.execute('player','basicability_zaalbar',5,'boss',decisions)
  self.assertLess(runtime.units['boss'].health,10000)
  self.assertEqual(runtime.native_coliseum_score.points,10000-runtime.units['boss'].health)
  self.assertGreater(runtime.native_coliseum_score.points,1)

 def test_no_scoring_after_native_encounter_is_terminal(self):
  runtime=self.fixture();runtime._emit(13,'boss',associated='player')
  runtime.turn_machine.status=3
  runtime.units['boss'].health=8500
  runtime._emit(13,'boss',associated='player')
  self.assertEqual(runtime.native_coliseum_score.points,500)

 def test_unsupported_late_callback_rolls_back_both_damage_and_score(self):
  runtime=self.fixture();runtime.units['boss'].health=10000
  allow(runtime.units['player'],'basicability_zaalbar',5)
  before=deepcopy((runtime.units,runtime.native_squad_blackboards,runtime.native_coliseum_score))
  with self.assertRaises(combat.UnsupportedCombat):runtime.execute('player','basicability_zaalbar',5,'boss',[])
  self.assertEqual(runtime.units,before[0])
  self.assertEqual(runtime.native_squad_blackboards.values,before[1].values)
  self.assertEqual(runtime.native_coliseum_score.points,before[2].points)


if __name__=='__main__':unittest.main()
