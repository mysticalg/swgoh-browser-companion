"""Complete counterfactual native gameplay, captures, records and quarantine."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace
import importlib
import unittest

import coliseum_combat_runtime as runner
import coliseum_combat_capture as captures
import coliseum_data_qualification as qualification
import coliseum_finish as finish
import coliseum_journal as journals
import coliseum_live_clock as clocks
import coliseum_records as records
import coliseum_settings as settings
from journey_damage import f32
from protocol import decode, first, field
import test_coliseum_combat_runtime as runtime_fixture
from test_coliseum_runtime_inputs import native_battle, NOW, MISSION


class ColiseumFinish(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # This explicitly counterfactual high-Era party must execute a real
        # victory through the same current public settings as the runner test.
        # No terminal status or score is assigned by this fixture.
        cls.initial, cls.squad = runtime_fixture.fixture(era_level=100)
        options = runtime_fixture.ColiseumCombatRuntimeTests().options()
        options['settings'] = runtime_fixture.current_settings()
        source = options['settings']
        values = dict(settings._COMBAT_DEFAULTS); values.update(source.values)
        values = {key: f32(value) if type(settings._COMBAT_DEFAULTS[key]) is float else value
                  for key, value in values.items()}
        cls.combat_settings = settings.CombatSettings(source.source_damage.version, source.metadata_version, values)
        cls.finish_settings = runtime_fixture.current_finish_settings()
        options['settings'] = replace(source, values=values)
        cls.window = options['event_window']
        cls.environment = SimpleNamespace(runtime=options['settings'], window=cls.window,
            qualification=dict(qualified=True,
                sourceMission=qualification.catalogue()['missionInputs']['DIFF01']))
        cls.planned = dict(properCombat=True, combatReady=False, mission=dict(MISSION), squad=cls.squad)
        # The account fixture remains counterfactual. Its clock wiring uses
        # the real monotonic provider, not marker strings or assigned samples.
        cls.live_clock = clocks.RealtimeClock(NOW)
        cls.executed_report = runner.run(native_battle(), cls.squad, cls.initial, NOW, MISSION,
                               finish_settings=cls.finish_settings, clock=cls.live_clock, **options)
        if not cls.executed_report['completedEncounter'] or cls.executed_report['blockers']:
            raise AssertionError(cls.executed_report['blockers'])

    def report(self):
        result = dict(self.__class__.executed_report)
        result['runtime'] = self.__class__.executed_report['runtime']._copy()
        return result

    def options(self):
        return dict(combat_settings=self.combat_settings, finish_settings=self.finish_settings,
            event_window=self.window, **captures.providers(self.environment, self.planned, self.initial))

    def entry(self, runtime, *, with_clock=True, journal=None, acknowledged=()):
        context = dict(player='fixture-player', eraId=self.window.event_id, boss='DRYAX', tier=1,
            dayIndex=0, closesAt=self.window.review_time, runId='fixture-run')
        journal = journals.Journal() if journal is None else journal
        identifier = b''.join(field(index + 1, MISSION[key]) for index, key in enumerate(
            ('campaign', 'map', 'node', 'difficulty', 'mission')))
        request = field(1, identifier) + field(4, self.squad) + field(7, 11)
        token = journal.begin(context, request, acknowledged=acknowledged)
        journal.update(token, 'started', receiptHash=finish._sha(runtime.native_original_battle_data))
        return finish.bind_entry(runtime, journal, token, context, request,
            live_clock=self.live_clock if with_clock else None, acknowledged=acknowledged)

    def test_real_callbacks_cleanup_and_score_field12_do_not_submit_without_entry_context(self):
        report = self.report(); runtime = report['runtime']
        before = runtime.native_coliseum_score.points
        value = finish.complete(report, **self.options())
        self.assertFalse(value.can_submit)
        self.assertEqual(value.score, before)
        self.assertEqual(value.protocol_outcome, 1)
        wire = decode(value.payload)
        self.assertEqual((first(wire, 3), first(wire, 7), first(wire, 13)), (1, 11, 1))
        points = decode(first(wire, 12))
        self.assertEqual(first(points, 2), before)
        self.assertEqual(len(wire.get(8, [])), len(records.records(runtime)))
        self.assertFalse(wire.get(1))
        self.assertEqual(runtime.native_current_encounter_id, '2')
        self.assertEqual(runtime.turn_machine.core_status, 1)
        self.assertEqual(runtime.turn_machine.next_state, 93)
        self.assertEqual(sum(row.get('action') == 'native encounter recovery executed' for row in runtime.trace), 2)
        self.assertEqual(runtime.initialization_blockers, [])

    def test_actual_quarantined_entry_and_completed_capture_are_required_for_submittable_bytes(self):
        report = self.report(); runtime = report['runtime']; entry = self.entry(runtime)
        value = finish.complete(report, entry=entry, **self.options())
        self.assertTrue(value.can_submit)
        self.assertEqual(finish.validate_prepared(runtime, value), value.payload)
        runtime.units[next(iter(runtime.units))].health += 1
        with self.assertRaisesRegex(ValueError, 'changed after'):
            finish.validate_prepared(runtime, value)

    def test_selected_terminal_integer_or_missing_bootstrap_cannot_create_finish(self):
        for change in ('no-bootstrap', 'no-evaluation', 'failed-run', 'pending-death'):
            report = self.report(); runtime = report['runtime']
            if change == 'no-bootstrap':runtime.native_coliseum_bootstrap_complete = False
            elif change == 'no-evaluation':runtime.trace = [row for row in runtime.trace if row.get('action') != 'native turn conditions evaluated']
            elif change == 'failed-run':report['blockers'] = ['Unfinished actual callback']
            else:runtime._active_tape = object()
            with self.subTest(change=change), self.assertRaises(ValueError):
                finish.complete(report, **self.options())

    def test_late_capture_failure_rolls_back_recovery_conditions_records_and_stage(self):
        report = self.report(); runtime = report['runtime']; before = finish._snapshot(runtime)
        options = self.options()
        options['capture_state_inputs'] = lambda current: {}
        with self.assertRaisesRegex(ValueError, 'final-state inputs'):
            finish.complete(report, **options)
        self.assertEqual(finish._snapshot(runtime), before)

    def test_missing_callback_records_and_unknown_initialization_work_remain_blockers(self):
        report = self.report(); runtime = report['runtime']; options = self.options()
        original = options['capture_metadata']
        options['capture_metadata'] = lambda current: dict(original(current), records=())
        with self.assertRaisesRegex(ValueError, 'records differ'):
            finish.complete(report, **options)
        report = self.report(); report['runtime'].initialization_blockers.append('An unimplemented real native callback')
        with self.assertRaisesRegex(ValueError, 'Unresolved initialization'):
            finish.complete(report, **self.options())

    def test_entry_from_another_runtime_and_uncertain_journal_are_rejected(self):
        report = self.report(); runtime = report['runtime']; entry = self.entry(runtime)
        with self.assertRaises(ValueError):finish.complete(self.report(), entry=entry, **self.options())
        entry.journal.update(entry.token, 'uncertain')
        with self.assertRaisesRegex(ValueError, 'not awaiting'):
            finish.complete(report, entry=entry, **self.options())

    def test_journal_binding_without_the_executed_clock_remains_diagnostic(self):
        report = self.report(); runtime = report['runtime']
        value = finish.complete(report, entry=self.entry(runtime, with_clock=False), **self.options())
        self.assertFalse(value.can_submit)
        self.assertTrue(any('real battle clock' in row for row in value.blockers))
        with self.assertRaises(ValueError):finish.validate_prepared(runtime, value)

    def test_only_explicit_accepted_same_job_receipts_can_precede_this_attempt(self):
        report = self.report(); runtime = report['runtime']
        prior = self.entry(runtime, with_clock=False)
        prior.journal.update(prior.token, 'acknowledged')
        current = self.entry(runtime, with_clock=False, journal=prior.journal, acknowledged=(prior.token,))
        finish._validate_entry(runtime, current)
        with self.assertRaisesRegex(ValueError, 'remains quarantined'):
            finish._validate_entry(runtime, replace(current, acknowledged=()))
        with self.assertRaisesRegex(ValueError, 'exact accepted same-job'):
            finish._validate_entry(runtime, replace(current, acknowledged=('0' * 32,)))
        prior.journal.update(prior.token, 'uncertain')
        with self.assertRaisesRegex(ValueError, 'exact accepted same-job'):
            finish._validate_entry(runtime, current)

    def test_entry_request_must_contain_the_exact_consumed_squad_and_mission(self):
        report = self.report(); runtime = report['runtime']; bound = self.entry(runtime, with_clock=False)
        context = dict(player='fixture-player', eraId=self.window.event_id, boss='DRYAX', tier=1,
            dayIndex=0, closesAt=self.window.review_time, runId='fixture-run')
        identifier = b''.join(field(index + 1, MISSION[key]) for index, key in enumerate(
            ('campaign', 'map', 'node', 'difficulty', 'mission')))
        wrong = field(1, identifier) + field(4, self.squad + field(4, 999)) + field(7, 11)
        with self.assertRaisesRegex(ValueError, 'constructed mission/squad'):
            finish.bind_entry(runtime, bound.journal, bound.token, context, wrong)

    def test_prepared_result_survives_reload_but_action_or_target_changes_do_not(self):
        report = self.report(); runtime = report['runtime']; entry = self.entry(runtime)
        value = finish.complete(report, entry=entry, **self.options())
        entry_type, result_type = finish.EntryBinding, finish.PreparedColiseumFinish
        importlib.reload(finish)
        self.assertIs(finish.EntryBinding, entry_type)
        self.assertIs(finish.PreparedColiseumFinish, result_type)
        self.assertEqual(finish.validate_prepared(runtime, value), value.payload)
        # Diagnostic rows are immutable snapshots and do not affect gameplay.
        runtime.trace.append(dict(action='diagnostic after final capture'))
        self.assertEqual(finish.validate_prepared(runtime, value), value.payload)
        actor = next(iter(runtime.action_states))
        old = runtime.action_states[actor]
        runtime.action_states[actor] = replace(old, actions=old.actions + 1)
        with self.assertRaisesRegex(ValueError, 'changed after'):
            finish.validate_prepared(runtime, value)
        runtime.action_states[actor] = old
        runtime.native_selected_targets[actor]['enemy'] = None
        with self.assertRaisesRegex(ValueError, 'changed after'):
            finish.validate_prepared(runtime, value)


if __name__ == '__main__':unittest.main()
