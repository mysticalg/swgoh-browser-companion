"""Counterfactual offline native encounter, never a linked-account battle."""
from dataclasses import replace
import json
from itertools import count
from pathlib import Path
import unittest
from unittest.mock import patch

from test_coliseum_upgrades import setUpModule
from test_coliseum_runtime_inputs import held_inputs, native_battle, NOW, MISSION, ID, DEF
import coliseum_combat_runtime as runner
import journey_combat as combat
import journey_death_scheduler as death_scheduler
from coliseum_configuration import NativeConstants, DATA_VERSION
from coliseum_settings import FinishSettings
from journey_source_damage import SourceDamageSettings, ControllerDeltas, DeltaTable
from protocol import decode, field


def fixture(*, era_level=None):
    initial, _ = held_inputs(empty_grants=True)
    if era_level is not None:
        status = decode(initial[84][0])
        status[3] = [field(1, 'MOROFF') + field(2, era_level)]
        status[5] = [era_level]
        initial[84] = [b''.join(field(key, value) for key, values in status.items() for value in values)]
    initial[2] = [field(3, 85)]
    # SquadCell.ProgressItem11 is copied to native DeathRequiredForEncounter.
    squad = field(1, field(1, ID) + field(2, DEF) + field(3, 0) + field(11, 1) + field(12, 2))
    for slot, base in enumerate(('PAO', 'SAWGERRERA', 'K2SO', 'BAZEMALBUS'), 1):
        identity = base + ':LOANED'
        squad += field(1, field(1, identity) + field(2, identity) + field(3, slot) + field(11, 1) + field(12, 1))
    return initial, squad + field(4, 62)


def encode_message(value):
    return b''.join(field(key, item) for key, rows in value.items() for item in rows)


def settings():
    # An explicit counterfactual settings profile. Combat scalars are the
    # previously native-verified interpreter profile; source damage uses the
    # source-proven linear-zero constructor settings. This is not a claim of
    # current post-override server settings. Production receives that capture.
    values = dict(runner._PROFILE_GUARDS)
    for prefix, base in [('UnitAttackCrit', 'UnitBaseAttackCritChance'),
                         ('UnitAbilityCrit', 'UnitBaseAbilityCritChance')]:
        values.update({prefix + 'RatingMod': 2400.0, prefix + 'ChanceLevelDeltaMin': 0.0,
                       prefix + 'ChanceLevelDeltaMax': .15, prefix + 'ChancePerLevelDelta': .01, base: .1})
    for prefix, base in [('UnitDodge', 'UnitBaseDodgeChance'), ('UnitDeflection', 'UnitBaseDeflectionChance')]:
        values.update({prefix + 'RatingMod': 1200.0, prefix + 'ChanceModLevelDeltaMin': 0.0,
                       prefix + 'ChanceModLevelDeltaMax': 0.0, prefix + 'ChancePerLevelDelta': 0.0, base: .02})
    values.update(UnitBaseResistChance=.15, UnitResistChanceModLevelDeltaMin=0.0,
        UnitResistChanceModLevelDeltaMax=.3, UnitResistChancePerLevelDelta=.05,
        EncounterStartLeaderAbilityDelay=.2, ColiseumTimerDisplaySeconds=900,
        FeatureUnlockLevelTurnOrderDisplay=4, EraOverchargeEnabled=False,
        BattleBypassEvasionCheckCategory='cannot_evade', HealthRecoveryImmunityTag='health_recovery',
        BlackboardRecentDamageContextValue='RECENT_DAMAGE_VALUE',
        BlackboardRecentRecoverContextValue='RECENT_RECOVER_VALUE',
        AbilityAiTeamHealingAllyHealthThreshold=30, AbilityAiTeamHealingAlliesMedianHealthThreshold=70,
        AbilityAiSelfHealingHealthThreshold=50, AbilityAiTeamKillAbilityTargetHealthThreshold=10,
        AbilityAiTargetLockEffectTag='target_lock', AbilityAiAllyDispelEffectTag='clearable_debuff',
        AbilityAiSelfDispelEffectTag='clearable_debuff', AbilityAiEnemyDispelEffectTag='clearable_buff',
        AbilityAiAOETargetThreshold=1, AbilityAiTeamIgnoreKillAbilityTargetHealthThreshold=50,
        AbilityAiTauntNumAlliesThreshold=1)
    source = SourceDamageSettings(DATA_VERSION, 'counterfactual-verified-profile',
                                  1, 0, 0, 1, 0, 0, False, 'era-level-delta', False, 'relic-level-delta')
    return runner.RuntimeSettings(source.metadata_version, values, source,
                                   ControllerDeltas(False, None, False, None), True, False)


def window():
    return runner.EventWindow('counterfactual-era11-boss', NOW - 86400, NOW + 864000,
                               NOW - 3600, NOW + 86400, NOW + 90000, NOW)


def current_settings():
    # Retained observed schema7 projection, including decoder exponents4/8
    # and enabled Overcharge. Production resolves each account's actual
    # metadata and overrides; group contributions still use its held status.
    row = json.loads((Path(__file__).parent / 'fixtures/coliseum-current-combat-settings.json').read_text())
    source = SourceDamageSettings(**row['sourceDamage'])
    tables = {identity: DeltaTable(identity, row['metadataVersion'],
                {int(key): value for key, value in values.items()}, row['segmentedContentVersion'])
              for identity, values in row['deltaTables'].items()}
    return runner.RuntimeSettings(row['metadataVersion'], row['combatSettings'], source,
        ControllerDeltas(False, None, True, tables['era-level-delta']), True)


def current_finish_settings():
    row = json.loads((Path(__file__).parent / 'fixtures/coliseum-current-combat-settings.json').read_text())
    return FinishSettings(DATA_VERSION, row['metadataVersion'], row['finishSettings'], row['segmentedContentVersion'])


class ColiseumCombatRuntimeTests(unittest.TestCase):
    def options(self):
        return dict(targeting_constants=NativeConstants(DATA_VERSION, 'TARGET_RANDOM_WEIGHTED_SWITCH',
            'default_pve', True), settings=settings(), event_window=window(), data=combat.catalogue())

    def test_real_seven_actor_opening_installs_uniques_and_fires_bootstrap_conditions(self):
        initial, squad = fixture()
        result = runner.prepare(native_battle(), squad, initial, NOW, MISSION, **self.options())
        self.assertTrue(result['prepared'], result['blockers'])
        runtime = result['runtime']
        self.assertEqual(len(runtime.units), 7)
        self.assertEqual(runtime.native_targeting.members['player'], [ID, 'PAO:LOANED',
                         'SAWGERRERA:LOANED', 'K2SO:LOANED', 'BAZEMALBUS:LOANED'])
        self.assertTrue(runtime.opening_applied)
        self.assertEqual([row['event'] for row in runtime.trace
                          if row.get('action') == 'native Coliseum bootstrap condition'], [4, 7])
        self.assertEqual(runtime.turn_machine.next_state, 29)
        self.assertEqual(runtime.turn_machine.status, 1)
        self.assertEqual(runtime.native_coliseum_score.points, 0)
        self.assertFalse(runtime.full_encounter_ready)
        self.assertFalse(runtime.native_coliseum_turn_order_feature_locked)

    def test_actual_resolved_settings_bootstrap_uses_override_tag_and_era_delta_table(self):
        initial, squad = fixture()
        options = self.options()
        options['settings'] = current_settings()
        options['finish_settings'] = current_finish_settings()
        result = runner.prepare(native_battle(), squad, initial, NOW, MISSION, **options)
        self.assertTrue(result['prepared'], result['blockers'])
        runtime = result['runtime']
        self.assertEqual(runtime.native_heal_mode.health_recovery_immunity_tag, 'health_steal_recovery')
        self.assertTrue(runtime.native_source_damage_settings.era_level_delta_table_enabled)
        self.assertFalse(runtime.native_coliseum_turn_order_feature_locked)
        self.assertEqual(runtime.native_coliseum_current_timestamp, NOW)
        self.assertEqual(runtime.native_recording.start_timestamp, NOW)
        self.assertEqual(runtime.native_recording.current_timestamp, NOW)
        checkpoint = runner._gameplay_checkpoint(runtime)
        changed = runtime._copy()
        changed.trace.append(dict(action='presentation-only diagnostic'))
        self.assertEqual(checkpoint, runner._gameplay_checkpoint(changed))
        changed.native_rng.next_int(100)
        self.assertNotEqual(checkpoint, runner._gameplay_checkpoint(changed))
        changed = runtime._copy()
        changed.native_recording.record_index += 1
        self.assertNotEqual(checkpoint, runner._gameplay_checkpoint(changed))

    def test_counterfactual_native_encounter_reaches_terminal_status_from_executed_turns(self):
        initial, squad = fixture(era_level=100)
        options = self.options()
        options.update(settings=current_settings(), finish_settings=current_finish_settings())
        result = runner.run(native_battle(), squad, initial, NOW, MISSION, **options)
        self.assertTrue(result['completedEncounter'], result['blockers'])
        self.assertEqual(result['encounterStatus'], 2)
        self.assertEqual(result['score'], 21000)
        self.assertGreater(result['actions'], 0)
        self.assertGreater(result['turns'], 0)
        self.assertFalse(result['resultSubmitted'])
        self.assertFalse(result['runtime']._pending_death_lifecycle())
        self.assertTrue(any(row.get('action') == 'native no-op SetTurnOrder called'
                            for row in result['runtime'].trace))
        self.assertTrue(any(row.get('action') == 'damage' for row in result['runtime'].trace))

    def test_explicit_real_clock_binding_drives_record_timestamps_without_retaining_provider(self):
        initial, squad = fixture(era_level=100)
        options = self.options()
        options.update(settings=current_settings(), finish_settings=current_finish_settings())
        ticks = count(1000.0, .25)
        with patch.object(runner.live_clock.time, 'monotonic', side_effect=lambda: next(ticks)), \
                patch.object(runner.live_clock.time, 'sleep', side_effect=AssertionError('No test sleep expected')):
            clock = runner.live_clock.RealtimeClock(NOW)
            result = runner.run(native_battle(), squad, initial, NOW, MISSION, clock=clock, **options)
            self.assertTrue(result['completedEncounter'], result['blockers'])
            runtime = result['runtime']
            self.assertEqual(runtime.native_coliseum_clock_sample, clock.last_sample)
            self.assertEqual(runtime.native_coliseum_clock_frame, clock.last_frame)
            self.assertEqual(runtime.native_coliseum_clock_identity, clock.identity)
            self.assertEqual(runtime.native_coliseum_current_timestamp, clock.last_sample[2])
            self.assertEqual(runtime.native_recording.current_timestamp, clock.last_sample[2])
            runner.live_clock.validate_runtime(clock, runtime)
            self.assertFalse(any(value is clock for value in vars(runtime).values()))

    def test_low_era_current_settings_reaches_real_defeat_with_partial_executed_score(self):
        initial, squad = fixture()
        options = self.options()
        options.update(settings=current_settings(), finish_settings=current_finish_settings())
        result = runner.run(native_battle(), squad, initial, NOW, MISSION, **options)
        self.assertTrue(result['completedEncounter'], result['blockers'])
        self.assertEqual(result['encounterStatus'], 3)
        self.assertEqual(result['score'], 5003)
        self.assertEqual(result['turns'], 24)
        self.assertFalse(result['runtime']._pending_death_lifecycle())
        self.assertFalse(result['resultSubmitted'])

    def test_simultaneous_death_proof_commits_only_identical_complete_checkpoints(self):
        initial, squad = fixture()
        result = runner.prepare(native_battle(), squad, initial, NOW, MISSION, **self.options())
        self.assertTrue(result['prepared'], result['blockers'])
        runtime = result['runtime']
        actors = (ID, 'PAO:LOANED')
        profile = death_scheduler.WaitProfile(.15, .7, True, 0)
        runtime.native_character_schedulers = {actor: death_scheduler.CharacterWaitScheduler(profile,
            state='Play Death', started=True) for actor in actors}
        before = {actor: runtime.units[actor].health for actor in actors}
        def independent(current, actor, **options):
            current.units[actor].health -= 1
        with patch.object(runner, '_quiet_death_frame', return_value=False), \
                patch.object(combat.CombatRuntime, '_advance_native_character_death', independent):
            runner._death_frame(runtime, actors, 1, 1 / 60)
        self.assertEqual({actor: runtime.units[actor].health for actor in actors},
                         {actor: value - 1 for actor, value in before.items()})
        self.assertEqual(runtime.trace[-1]['orders'], 2)
        checkpoint = runner._gameplay_checkpoint(runtime)
        def conflicting(current, actor, **options):
            current.units[actor].health = current.native_round_record_index + 1
            current.native_round_record_index += 1
        with patch.object(runner, '_quiet_death_frame', return_value=False), \
                patch.object(combat.CombatRuntime, '_advance_native_character_death', conflicting):
            with self.assertRaisesRegex(runner.UnsupportedColiseumRuntime, 'different gameplay/records/RNG'):
                runner._death_frame(runtime, actors, 2, 1 / 60)
        self.assertEqual(runner._gameplay_checkpoint(runtime), checkpoint)

    def test_review_cutoff_not_schedule_end_selects_the_real_timer_branch(self):
        initial, squad = fixture()
        options = self.options()
        options['event_window'] = replace(window(), review_time=NOW + 899)
        result = runner.prepare(native_battle(), squad, initial, NOW, MISSION, **options)
        self.assertFalse(result['prepared'])
        self.assertIsNone(result['runtime'])
        self.assertIn('near-event-end countdown', result['blockers'][0])

    def test_unqualified_returned_enemy_ability_is_blocked_before_opening(self):
        initial, squad = fixture()
        wire = decode(native_battle())
        # An otherwise decodable native enemy reference outside the29 exact
        # current-cache abilities cannot borrow a general catalogue entry.
        reference = field(1, 'basicability_zaalbar') + field(4, (1 << 64) - 1)
        wire[11][0] += field(62, reference)
        result = runner.prepare(encode_message(wire), squad, initial, NOW, MISSION, **self.options())
        self.assertFalse(result['prepared'])
        self.assertTrue(any('lacks current source qualification' in row for row in result['blockers']),
                        result['blockers'])
        self.assertEqual(result['runtime'].trace, [])

    def test_returned_weighted_opponent_cannot_borrow_player_weight_set(self):
        initial, squad = fixture()
        wire = decode(native_battle())
        encounter = decode(wire[4][0])
        opponent = decode(encounter[1][0])
        opponent[3], opponent[5] = [4], [b'default_pvp']
        encounter[1] = [encode_message(opponent)]
        wire[4] = [encode_message(encounter)]
        result = runner.prepare(encode_message(wire), squad, initial, NOW, MISSION, **self.options())
        self.assertFalse(result['prepared'])
        self.assertIn('Weighted opponent targeting', result['blockers'][0])
        self.assertEqual(result['runtime'].trace, [])

    def test_constructor_receives_actual_overcharge_boolean_without_enabling_by_roster(self):
        initial, squad = fixture()
        for enabled in (False, True):
            options = self.options(); current = options['settings']
            options['settings'] = replace(current, values=dict(current.values, EraOverchargeEnabled=enabled))
            with self.subTest(enabled=enabled), patch.object(runner.inputs, 'build', return_value=dict(
                    initialized=False, runtime=None, blockers=['constructor inspection stop'])) as build:
                result = runner.prepare(native_battle(), squad, initial, NOW, MISSION, **options)
            self.assertFalse(result['prepared'])
            self.assertIs(build.call_args.kwargs['era_overcharge_enabled'], enabled)

    def test_missing_settings_or_era_transition_flag_cannot_begin_an_opening(self):
        initial, squad = fixture()
        for change in ('missing-critical', 'era-flag', 'metadata', 'decimal-scale', 'stat-decimal-scale',
                       'unique-stacking', 'missing-overcharge', 'invalid-overcharge'):
            options = self.options()
            current = options['settings']
            if change == 'missing-critical':
                values = dict(current.values)
                values.pop('UnitAttackCritRatingMod')
                current = replace(current, values=values)
            elif change == 'era-flag':
                current = replace(current, is_era_battle=False)
            elif change in ('decimal-scale', 'stat-decimal-scale'):
                values = dict(current.values)
                values['DecimalScale' if change == 'decimal-scale' else 'StatDecimalScale'] = 0
                current = replace(current, values=values)
            elif change == 'unique-stacking':
                current = replace(current, values=dict(current.values, UseUniqueAbilityStackingLine=True))
            elif change in ('missing-overcharge', 'invalid-overcharge'):
                values = dict(current.values)
                if change == 'missing-overcharge':
                    values.pop('EraOverchargeEnabled')
                else:
                    values['EraOverchargeEnabled'] = 1
                current = replace(current, values=values)
            else:
                current = replace(current, metadata_version='different')
            options['settings'] = current
            result = runner.prepare(native_battle(), squad, initial, NOW, MISSION, **options)
            self.assertFalse(result['prepared'])
            if result['runtime'] is not None:
                self.assertFalse(result['runtime'].opening_applied)


if __name__ == '__main__':
    unittest.main()
