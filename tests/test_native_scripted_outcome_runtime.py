"""Actual common chance scheduling and real evaluated scripted overrides."""
from copy import deepcopy
from dataclasses import replace
import unittest

from test_coliseum_upgrades import setUpModule
from test_coliseum_battle_query_runtime import BattleQueryRuntime
import journey_combat as combat
import journey_lifecycle as lifecycle
from journey_rng import JavaRandom


class NativeResolutionRuntime(unittest.TestCase):
    def fixture(self):
        runtime=BattleQueryRuntime().fixture()
        runtime.configure_native_turn_state(lifecycle.TurnMachine('moroff',status=1))
        runtime.configure_native_scripted_outcomes(native_build='0.41.1')
        return runtime

    def execute(self,runtime,*,chance=100,context_value=1.0):
        identity='player_defeat_CE'
        definition=dict(runtime.data['effect'][identity],chance=chance)
        runtime.data=dict(runtime.data,effect=dict(runtime.data['effect'],**{identity:definition}))
        shadow=runtime._copy()
        pool=('boss','moroff','ally')
        checkpoint=dict(effect=identity,owner='moroff',targets=list(pool))
        tape=combat.SeededDecisions(shadow.native_rng,shadow.trace,checkpoint)
        shadow._active_tape=tape;context=[{'moroff':context_value}]
        shadow._effect(identity,'moroff',None,context,[],tape)
        shadow._active_tape=None
        runtime.__dict__.update(shadow.__dict__)
        return context[-1]

    def test_all_native_chance_draws_are_consumed_even_when_concrete_module_ignores_failures(self):
        runtime=self.fixture();expected=JavaRandom(0);expected.seed=runtime.native_rng.seed
        for _ in runtime.units:expected.next_int(100)
        result=self.execute(runtime,chance=0)
        self.assertEqual(result,{'moroff':1.0,'ally':1.0,'boss':1.0})
        self.assertEqual(runtime.native_rng.seed,expected.seed)
        self.assertEqual([row['target'] for row in runtime.trace if row.get('kind')=='chanceRoll'],
                         ['boss','moroff','ally'])
        self.assertEqual((runtime.turn_machine.status,runtime.turn_machine.override,
                          runtime.turn_machine.victory_star_override),(1,3,0))
        self.assertIsNone(runtime.turn_machine.immediate_state)
        self.assertIsNone(runtime.outcome)
        event=runtime.validate_native_scripted_outcome()
        self.assertEqual(event.chance_failures,frozenset(runtime.units))

    def test_failed_contextual_gate_does_not_write_override_or_draw_chance(self):
        runtime=self.fixture();before=runtime.native_rng.seed
        self.assertEqual(self.execute(runtime,context_value=0.0),{})
        self.assertEqual(runtime.native_rng.seed,before)
        self.assertEqual(runtime.turn_machine.override,0)
        self.assertEqual(runtime.native_scripted_outcome_events,[])

    def test_receipt_tampering_or_unexecuted_override_is_rejected(self):
        runtime=self.fixture();runtime.turn_machine.override=3
        with self.assertRaisesRegex(combat.UnsupportedCombat,'Actual executed'):
            runtime.validate_native_scripted_outcome()
        runtime.turn_machine.override=0;self.execute(runtime)
        event=runtime.native_scripted_outcome_events[-1]
        runtime.native_scripted_outcome_events[-1]=replace(event,context_value=0.0)
        with self.assertRaisesRegex(combat.UnsupportedCombat,'contextual gate'):
            runtime.validate_native_scripted_outcome()
        runtime.native_scripted_outcome_events[-1]=event
        runtime.turn_machine.override=2
        with self.assertRaisesRegex(combat.UnsupportedCombat,'changed without'):
            runtime.validate_native_scripted_outcome()

    def test_native_resolution_without_actual_machine_rolls_back_shared_rng(self):
        runtime=self.fixture();runtime.turn_machine=None
        before=deepcopy((runtime.units,runtime.native_rng.seed,runtime.criteria,runtime.native_scripted_outcome_events))
        with self.assertRaisesRegex(combat.UnsupportedCombat,'Actual native FSM'):
            self.execute(runtime)
        self.assertEqual((runtime.units,runtime.native_rng.seed,runtime.criteria,runtime.native_scripted_outcome_events),before)


if __name__=='__main__':unittest.main()
