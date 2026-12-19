import sys,unittest
from pathlib import Path
from dataclasses import replace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'helper'))
from journey_finish_request import RetreatInputs,prepare_retreat
from journey_final_state import NativeBattleState
from journey_runtime_state import capture_runtime_state
from journey_results import UnsupportedResult
from protocol import decode,first,text
from journey_statistics_capture import CaptureInputs,capture_statistics
import test_journey_quit_runtime as fixture
from copy import deepcopy
from journey_quit_runtime import PveQuitProfile
PROFILE=PveQuitProfile('BattleControllerPveModule','BattlePauseNoOpController','NguiTransitionController','DG.Tweening.Core.TweenManager',0,False,True,False)

class FinishRequestTests(unittest.TestCase):
 def fixture(self):
  helper=fixture.QuitRuntimeTests();runtime=helper.runtime();helper.request(runtime)
  squad=tuple(key for key,unit in runtime.native_statistics_units.items() if unit.owner==0)
  captures=CaptureInputs(squad,len(squad),1,0,{},())
  state_inputs=helper.state_inputs(runtime)
  inputs=RetreatInputs(capture_runtime_state(runtime,**state_inputs),capture_statistics(runtime,captures),(),(),(),1,False,False,False,(),captures,state_inputs)
  return runtime,inputs
 def test_captured_statistics_and_retreat_outcome_are_preserved(self):
  runtime,inputs=self.fixture();wire=decode(prepare_retreat(runtime,inputs,profile=PROFILE))
  self.assertEqual(first(wire,3),3);self.assertEqual(first(wire,7),1);self.assertEqual(first(wire,13),1)
  effect=decode(first(decode(first(wire,10)),3));self.assertIn(text(effect,1),runtime.criteria.effects);self.assertEqual(first(effect,2),runtime.criteria.effects[text(effect,1)])
  self.assertEqual(first(decode(first(wire,2)),3),1)
 def test_invented_effect_progress_and_pending_work_are_rejected(self):
  runtime,inputs=self.fixture()
  for changed in (replace(inputs,pending_operations=('damage',)),replace(inputs,timed_out=True),replace(inputs,statistics=dict(inputs.statistics,effectStat=[dict(effectDescriptiveTag='THERMAL_DETONATOR',executionCount=100)]))):
   with self.assertRaises(UnsupportedResult):prepare_retreat(runtime,changed,profile=PROFILE)
  runtime.turn_machine.status=2
  with self.assertRaises(UnsupportedResult):prepare_retreat(runtime,inputs,profile=PROFILE)

 def test_non_pve_profile_and_invented_ability_usage_are_rejected(self):
  runtime,inputs=self.fixture()
  with self.assertRaises(ValueError):prepare_retreat(runtime,inputs,profile=replace(PROFILE,battle_type_module='BattleControllerPvpModule'))
  changed=replace(inputs,statistics=dict(inputs.statistics,abilityStat=[dict(abilityDescriptiveTag='invented',executionCount=100)]))
  with self.assertRaises(UnsupportedResult):prepare_retreat(runtime,changed,profile=PROFILE)

 def test_every_category_statistic_must_match_native_runtime_observers(self):
  runtime,inputs=self.fixture()
  for name,key in (('killStat','killCount'),('deathStat','deathCount'),('damageFromStat','cumulativeDamageAmount'),('damageToStat','cumulativeDamageAmount'),('healingFromStat','cumulativeHealingAmount'),('playerCritCountStat','critCount'),('unitStat','unitCount')):
   statistics=deepcopy(inputs.statistics)
   statistics[name][0][key]+=100
   with self.subTest(name=name),self.assertRaisesRegex(UnsupportedResult,'executed native combat checkpoints'):
    prepare_retreat(runtime,replace(inputs,statistics=statistics),profile=PROFILE)
 def test_streaks_turns_and_scalars_cannot_be_supplied_as_desired_quest_totals(self):
  runtime,inputs=self.fixture()
  for name,value in (('unitTurnStat',[dict(unitId='a',turnCount=100)]),('playerCategoryTurnStreak',[dict(unitCategory='selftag_zamwesell',unitCount=100)]),('playerCategoryTurnStreakBeforeEnemyTurn',[dict(unitCategory='selftag_zamwesell',unitCount=100)]),('playerMostEnemiesDefeatedPerTurn',100),('playerSuccessfulEvasions',100),('battleTurnCount',100)):
   with self.subTest(name=name),self.assertRaises(UnsupportedResult):
    prepare_retreat(runtime,replace(inputs,statistics=dict(inputs.statistics,**{name:value})),profile=PROFILE)
 def test_changed_native_kill_and_death_callbacks_require_a_fresh_complete_capture(self):
  runtime,inputs=self.fixture()
  runtime.criteria.kill(runtime.units['a'])
  runtime.battle_statistics.unit_killed(runtime._statistics_unit('a'))
  runtime.battle_statistics.unit_died(runtime._statistics_unit('b'))
  runtime.battle_tracking.opponent_unit_died()
  runtime.battle_statistics.finalize_enemy_deaths();runtime.battle_tracking.finalize_stats()
  with self.assertRaises(UnsupportedResult):prepare_retreat(runtime,inputs,profile=PROFILE)
  fresh=replace(inputs,statistics=capture_statistics(runtime,inputs.statistics_inputs))
  wire=decode(prepare_retreat(runtime,fresh,profile=PROFILE));self.assertEqual(first(wire,3),3)
  self.assertTrue(any(row['killCount']==1 for row in fresh.statistics['killStat']))
  self.assertEqual(runtime.battle_statistics.unit_stats['b'].deaths,1)
  # This captured fixture has no victim category tags. Its death cannot be
  # relabeled as a Droid/Light/Dark defeat merely because it is an opponent.
  self.assertFalse(any(row['deathCount']==1 for row in fresh.statistics['deathStat']))
 def test_incomplete_statistics_checkpoints_or_missing_capture_inputs_are_rejected(self):
  runtime,inputs=self.fixture()
  with self.assertRaises(UnsupportedResult):prepare_retreat(runtime,replace(inputs,statistics_inputs=None),profile=PROFILE)
  runtime.battle_tracking.current_enemy_deaths_per_turn=1
  with self.assertRaises(UnsupportedResult):prepare_retreat(runtime,inputs,profile=PROFILE)

 def test_empty_or_stale_unit_snapshots_cannot_replace_runtime_capture(self):
  runtime,inputs=self.fixture()
  with self.assertRaisesRegex(UnsupportedResult,'actual runtime controller'):
   prepare_retreat(runtime,replace(inputs,state=NativeBattleState('1','1',123,(),(),())),profile=PROFILE)
  runtime.units['a'].health-=1000
  with self.assertRaisesRegex(UnsupportedResult,'actual runtime controller'):
   prepare_retreat(runtime,inputs,profile=PROFILE)
  with self.assertRaises(UnsupportedResult):prepare_retreat(runtime,replace(inputs,state_inputs={}),profile=PROFILE)
 def test_stale_special_cooldown_is_rejected_without_changing_statistics(self):
  runtime,inputs=self.fixture();before=deepcopy(runtime.criteria)
  ability=next(key for key,row in runtime.units['a'].abilities.items() if row['kind']=='special')
  runtime.units['a'].cooldowns[ability]+=1000
  with self.assertRaisesRegex(UnsupportedResult,'actual runtime controller'):
   prepare_retreat(runtime,inputs,profile=PROFILE)
  self.assertEqual(before,runtime.criteria)
  fresh=replace(inputs,state=capture_runtime_state(runtime,**inputs.state_inputs))
  wire=decode(prepare_retreat(runtime,fresh,profile=PROFILE));player=decode(first(decode(first(wire,2)),6))
  cooldowns={text(decode(raw),1):first(decode(raw),2) for raw in player.get(6,[])}
  self.assertEqual(cooldowns[ability],runtime.units['a'].cooldowns[ability])
