"""Legal instance-update record outputs stay intact; gameplay still agrees."""
from dataclasses import replace
from collections import defaultdict
from pathlib import Path
import base64
import json
import unittest
from unittest.mock import patch

from test_coliseum_upgrades import setUpModule
import test_coliseum_combat_runtime as fixture
import test_coliseum_combat_environment as environment_fixture
import coliseum_combat_capture as captures
import coliseum_combat_environment as environment
import coliseum_combat_plan as plans
import coliseum_combat_runtime as runner
import coliseum_finish as finish
import coliseum_records as records
import journey_combat as combat
import journey_death_scheduler as scheduler
from protocol import field


class DeathConfluence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        initial, squad = fixture.fixture()
        options = fixture.ColiseumCombatRuntimeTests().options()
        options.update(settings=fixture.current_settings(), finish_settings=fixture.current_finish_settings())
        prepared = runner.prepare(fixture.native_battle(), squad, initial, fixture.NOW, fixture.MISSION, **options)
        assert prepared['prepared'], prepared['blockers']
        cls.prepared = prepared['runtime']

    def runtime(self):
        value = self.prepared._copy()
        actors = (fixture.ID, 'PAO:LOANED')
        profile = scheduler.WaitProfile(.15, .7, True, 0)
        value.native_character_schedulers = {actor: scheduler.CharacterWaitScheduler(profile,
            state='Play Death', started=True) for actor in actors}
        return value, actors

    @staticmethod
    def callback(actors, *, gameplay=False, random=False):
        def invoke(current, actor, **options):
            # A controlled callback-order witness. Real source-generated
            # expiry/dispel callbacks are exercised by the Tier3 replay.
            extra = actor == actors[0] and not current.native_character_schedulers[actors[1]].finished
            if extra:
                records.invoke(current, 'BattleConditionRecordDO')
                if random:current.native_rng.next_int(100)
            if gameplay:
                current.units[actor].health = current.native_recording.record_index + 1
            else:
                current.units[actor].health -= 1
            records.invoke(current, 'BattleRecoveryRecordDO', source_unit_id=actor, source_owner=0,
                target_unit_id=actor, target_owner=0, recovery_type=0, amount=1.0,
                excess_amount=0.0, parent_record=None)
            current.native_character_schedulers[actor].finished = True
        return invoke

    def test_record_count_and_enabled_sequence_remain_the_chosen_actual_schedule(self):
        runtime, actors = self.runtime()
        start, count = runtime.native_recording.record_index, len(runtime.native_recording.records)
        with patch.object(runner, '_quiet_death_frame', return_value=False), \
                patch.object(combat.CombatRuntime, '_advance_native_character_death', self.callback(actors)):
            runner._death_frame(runtime, actors, 1, 1 / 60)
        recorder = runtime.native_recording
        recorder.validate()
        self.assertEqual(recorder.record_index, start + 3)
        self.assertEqual([row.record_index for row in recorder.records[count:]], [start + 1, start + 2])
        self.assertEqual([row[0] for row in recorder.invocations[-3:]],
            ['BattleConditionRecordDO', 'BattleRecoveryRecordDO', 'BattleRecoveryRecordDO'])
        self.assertEqual(runtime.trace[-1]['chosenOrder'], actors)
        self.assertEqual(runtime.trace[-1]['orders'], 2)
        self.assertTrue(runtime.trace[-1]['diagnosticRecordStateVaries'])
        # Global capture/PreparedFinish sealing still includes every byte of
        # actual record state. The confluence-only view never reaches it.
        before = finish._snapshot(runtime)
        changed = runtime._copy(); changed.native_recording.record_index += 1
        self.assertNotEqual(before, finish._snapshot(changed))
        changed = runtime._copy()
        changed.native_recording.records[-1] = replace(changed.native_recording.records[-1],
            amount=changed.native_recording.records[-1].amount + 1)
        self.assertNotEqual(before, finish._snapshot(changed))
        changed = runtime._copy(); changed.native_recording.invocations.pop()
        self.assertNotEqual(before, finish._snapshot(changed))

    def test_gameplay_or_rng_difference_keeps_every_candidate_uncommitted(self):
        for options in (dict(gameplay=True), dict(random=True)):
            with self.subTest(options=options):
                runtime, actors = self.runtime()
                before = runner._gameplay_checkpoint(runtime)
                with patch.object(runner, '_quiet_death_frame', return_value=False), \
                        patch.object(combat.CombatRuntime, '_advance_native_character_death',
                                     self.callback(actors, **options)):
                    with self.assertRaisesRegex(runner.UnsupportedColiseumRuntime, 'different gameplay/records/RNG'):
                        runner._death_frame(runtime, actors, 1, 1 / 60)
                self.assertEqual(before, runner._gameplay_checkpoint(runtime))

    def test_record_listeners_and_invalid_source_logs_cannot_borrow_independence(self):
        runtime, _ = self.runtime()
        runtime.native_coliseum_domain_record_subscribers = ('unqualified-listener',)
        with self.assertRaisesRegex(runner.UnsupportedColiseumRuntime, 'without record listeners'):
            runner._callback_confluence_checkpoint(runtime)
        runtime.native_coliseum_domain_record_subscribers = ()
        runtime.native_recording.record_index += 1
        with self.assertRaisesRegex(records.UnsupportedRecording, 'index sequence'):
            runner._callback_confluence_checkpoint(runtime)

    def test_record_controller_subclass_cannot_inherit_the_no_listener_proof(self):
        runtime, _ = self.runtime()
        class UnknownRecorder(records.NativeRecorder):
            pass
        recorder = object.__new__(UnknownRecorder)
        recorder.__dict__.update(runtime.native_recording.__dict__)
        runtime.native_recording = recorder
        with self.assertRaisesRegex(runner.UnsupportedColiseumRuntime, 'without record listeners'):
            runner._callback_confluence_checkpoint(runtime)


class TierThreeConfluence(unittest.TestCase):
    def inputs(self):
        packet = json.loads((Path(__file__).parent / 'fixtures/coliseum-terentatek-tier3-confluence.json').read_text())
        read = base64.b64decode
        initial = {int(tag): [read(raw) for raw in values] for tag, values in packet['initial'].items()}
        self.assertEqual(set(initial), {5, 84})
        initial[2] = [field(3, packet['playerLevel'])]
        squad, battle, now = read(packet['squad']), read(packet['battleData']), packet['serverTime']
        plan = plans.plan(initial, now)
        self.assertIsNotNone(plan)
        self.assertEqual(plan['mission'], packet['mission'])
        self.assertEqual(plan['squad'], squad)
        bound = environment.bind(plan, **environment_fixture.actual())
        return packet, initial, squad, battle, now, plan, bound

    def test_native_aoe_and_real_death_callbacks_have_different_valid_log_counts(self):
        packet, initial, squad, battle, now, plan, bound = self.inputs()
        report = runner.prepare(battle, squad, initial, now, plan['mission'], **bound.run_options())
        self.assertTrue(report['prepared'], report['blockers'])
        runtime = report['runtime']
        actors = ('BAZEMALBUS:LOANED', 'PAO:LOANED', 'SAWGERRERA:LOANED')
        # Explicit counterfactual pre-hit pool checkpoint. The real native
        # AoE leaf creates damage/death latches, then actual CharacterFsm
        # finish callbacks expire/dispel these opening effects. No callback,
        # record call, RNG draw, effect result or death completion is mocked.
        for actor in actors:
            runtime.units[actor].health = 1
            runtime.units[actor].protection = 0
        boss = runtime.native_targeting.members['opponent'][0]
        runtime.replay_seeded_effect_checkpoint('specialability_terentatek01_coliseum_damage_all',
            boss, qualified_targets=actors)
        self.assertEqual(set(runtime.native_character_schedulers), set(actors))
        indices = []
        original = runner._callback_confluence_checkpoint
        def observed(current):
            indices.append(current.native_recording.record_index)
            return original(current)
        with patch.object(runner, '_callback_confluence_checkpoint', side_effect=observed):
            runner._death_frame(runtime, actors, 1, 1)
            runner._death_frame(runtime, actors, 2, 1)
        self.assertEqual(sorted(indices), [231, 231, 231, 232, 232, 232])
        self.assertEqual(runtime.native_recording.record_index, 232)
        runtime.native_recording.validate()
        self.assertEqual(runtime.trace[-1]['orders'], 6)
        self.assertEqual(runtime.trace[-1]['chosenOrder'], actors)
        self.assertTrue(runtime.trace[-1]['diagnosticRecordStateVaries'])

    def test_sanitized_counterfactual_native_callbacks_finish_and_keep_the_full_seal(self):
        packet, initial, squad, battle, now, plan, bound = self.inputs()
        original = runner._callback_confluence_checkpoint
        indices_by_frame = defaultdict(set)
        def observed(current):
            indices_by_frame[current.native_coliseum_clock_frame].add(current.native_recording.record_index)
            return original(current)
        with patch.object(runner, '_callback_confluence_checkpoint', side_effect=observed):
            report = runner.run(battle, squad, initial, now, plan['mission'], **bound.run_options())
        self.assertTrue(report['completedEncounter'], report['blockers'])
        self.assertEqual({key: report[key] for key in packet['expectedCounterfactual']},
                         packet['expectedCounterfactual'])
        self.assertTrue(indices_by_frame)
        runtime = report['runtime']
        runtime.native_recording.validate()
        self.assertTrue(any(row.get('diagnosticRecordStateVaries') for row in runtime.trace))
        prepared = finish.complete(report, combat_settings=bound.combat, finish_settings=bound.finish,
            event_window=bound.window, **captures.providers(bound, plan, initial))
        self.assertEqual(prepared.score, report['score'])
        self.assertFalse(prepared.can_submit)  # No live entry or actual transport clock.
        self.assertEqual(finish._snapshot(runtime), prepared.final_snapshot)
        # Exercise the unchanged seal before its separate live-entry guard.
        # The counterfactual object still has no real entry/clock and cannot
        # pass the rest of validate_prepared or authorize a submission.
        seal_only = replace(prepared, can_submit=True)
        recorder = runtime.native_recording
        recorder.record_index += 1
        with self.assertRaisesRegex(ValueError, 'Gameplay changed after the native final capture'):
            finish.validate_prepared(runtime, seal_only)
        recorder.record_index -= 1
        invocation = recorder.invocations.pop()
        with self.assertRaisesRegex(ValueError, 'Gameplay changed after the native final capture'):
            finish.validate_prepared(runtime, seal_only)
        recorder.invocations.append(invocation)
        record = recorder.records.pop()
        with self.assertRaisesRegex(ValueError, 'Gameplay changed after the native final capture'):
            finish.validate_prepared(runtime, seal_only)
        recorder.records.append(record)
        self.assertEqual(finish._snapshot(runtime), prepared.final_snapshot)


if __name__ == '__main__':
    unittest.main()
