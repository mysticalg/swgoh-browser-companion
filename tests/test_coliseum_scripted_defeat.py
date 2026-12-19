"""Executed ENDLESS candidate effects in a NORMAL diagnostic component fixture.

The returned NORMAL NPC definition is retained. This does not manufacture or
admit an ENDLESS NPC. Nineteen real counter-effect checkpoints establish the
controlled initial component state; the next genuine boss EOT increments20
and executes the pinned candidate's conditional defeat. The complete native
turn runner and finish adapter must then use override3 while status stays1.
No health, earned score, terminal state or result is assigned by the test.
"""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from test_coliseum_upgrades import setUpModule
import test_coliseum_terentatek_runtime as fixture
import coliseum_combat_runtime as runner
import coliseum_finish as finish


class ExecutedScriptedColiseumDefeat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.initial,cls.squad=fixture.party()
        cls.options=fixture.options()
        prepared=runner.prepare(fixture.native_battle(),cls.squad,cls.initial,fixture.shared.NOW,
                                fixture.MISSION,**cls.options)
        if not prepared['prepared']:raise AssertionError(prepared['blockers'])
        runtime=prepared['runtime'];boss=runtime.native_targeting.members['opponent'][0]
        counter='uniqueability_coliseumboss01_endless_turncount_blackboard_increase'
        for _ in range(19):runtime.replay_seeded_effect_checkpoint(counter,boss,qualified_targets=(boss,))
        cls.counter_name=runtime.data['effect'][counter]['blackboardName'];cls.boss=boss
        cls.initial_counter=runtime.units[boss].blackboard[cls.counter_name]
        runtime.replay_seeded_effect_checkpoint('uniqueability_coliseumboss01_endless_EOT_handler',boss,
                                                qualified_targets=(boss,))
        cls.before_override=runtime.turn_machine.override
        with patch.object(runner,'prepare',return_value=prepared):
            cls.report=runner.run(fixture.native_battle(),cls.squad,cls.initial,fixture.shared.NOW,
                                  fixture.MISSION,**cls.options)

    def test_twentieth_actual_counter_application_forces_defeat_through_real_terminal_evaluation(self):
        report=self.report;self.assertTrue(report['completedEncounter'],report['blockers'])
        runtime=report['runtime']
        self.assertEqual(self.before_override,0)
        self.assertEqual(self.initial_counter,19.0)
        self.assertEqual(runtime.units[self.boss].blackboard[self.counter_name],20.0)
        self.assertEqual((runtime.turn_machine.status,runtime.turn_machine.override,
                          runtime.turn_machine.victory_star_override),(1,3,0))
        self.assertIsNone(runtime.outcome)
        self.assertEqual(runtime.turn_machine.immediate_state,42)
        self.assertTrue(runner.terminal_boundary_ready(runtime,require_recording=True))
        receipt=runtime.validate_native_scripted_outcome(require_recording=True)
        self.assertEqual(receipt.effect_id,'player_defeat_CE')
        self.assertTrue(all(unit.health>0 for unit in runtime.units.values()))
        self.assertGreater(report['actions'],0)
        self.assertGreater(report['score'],0)
        evaluated=[row for row in runtime.trace if row.get('action')=='native turn conditions evaluated'
                   and row.get('override')==3 and row.get('immediateState')==42]
        self.assertTrue(evaluated)
        # A bare store is not a completed encounter. Removing the subsequent
        # evaluator receipt cannot make the source-written override submittable.
        changed=runtime._copy()
        changed.trace=[row for row in changed.trace if row.get('action')!='native turn conditions evaluated']
        with self.assertRaisesRegex(ValueError,'actual matching'):
            runner.terminal_boundary_ready(changed,require_recording=True)

    def test_full_defeat_cleanup_and_payload_preserve_executed_score_and_status_override(self):
        self.assertTrue(self.report['completedEncounter'],self.report['blockers'])
        report=dict(self.report,runtime=self.report['runtime']._copy())
        runtime=report['runtime'];source=self.options['settings']
        settings=fixture.settings.CombatSettings(source.source_damage.version,source.metadata_version,
            dict(source.values),source.source_damage.segmented_content_version)
        environment=SimpleNamespace(runtime=source,window=self.options['event_window'],
            qualification=dict(qualified=True,sourceMission=fixture.qualification.qualified_missions('TERENTATEK')['DIFF01']))
        plan=dict(properCombat=True,combatReady=False,mission=dict(fixture.MISSION),squad=self.squad)
        value=finish.complete(report,combat_settings=settings,finish_settings=self.options['finish_settings'],
            event_window=environment.window,**fixture.captures.providers(environment,plan,self.initial))
        wire=fixture.decode(value.payload)
        self.assertEqual((value.native_outcome,value.protocol_outcome),(1,2))
        self.assertEqual(fixture.first(fixture.decode(fixture.first(wire,12)),2),self.report['score'])
        self.assertEqual((runtime.turn_machine.status,runtime.turn_machine.override),(1,3))
        self.assertEqual((runtime.turn_machine.core_status,runtime.turn_machine.next_state),(2,116))
        self.assertFalse(any(row.get('action')=='native encounter recovery executed' for row in runtime.trace))
        self.assertFalse(value.can_submit)


if __name__=='__main__':unittest.main()
