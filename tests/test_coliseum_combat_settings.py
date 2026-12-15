"""Selected actual arithmetic, timer, healing and NPC-provider settings."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
import importlib
import unittest
from unittest.mock import patch

import coliseum_settings as settings
from journey_damage import f32
from test_coliseum_settings import metadata, entry, Session, VERSION


class CombatSettings(unittest.TestCase):
    def test_exact_constructor_values_are_not_old_configured_snapshots(self):
        value = settings.resolve_combat_settings(metadata(), {})
        self.assertEqual(len(value.values), 58)
        self.assertEqual((value.values['DecimalScale'], value.values['StatDecimalScale']), (0, 0))
        self.assertIs(value.values['UseUniqueAbilityStackingLine'], False)
        self.assertIs(value.values['EraOverchargeEnabled'], False)
        self.assertEqual(tuple(value.values[name] for name in ('OpponentPveAbilityAINodeChance',
            'OpponentColiseumAbilityAINodeChance', 'ConditionPriorityDefaultExpirationValue',
            'ConditionPriorityDefaultTriggerValue')), (70, 100, 100000, 100000))
        for prefix in ('UnitAbilityCrit', 'UnitAttackCrit'):
            self.assertEqual(value.values[prefix + 'ChanceLevelDeltaMax'], 1)
            self.assertEqual(value.values[prefix + 'ChanceLevelDeltaMin'], 0)
            self.assertEqual(value.values[prefix + 'ChancePerLevelDelta'], 0)
            self.assertEqual(value.values[prefix + 'RatingMod'], 100)
        self.assertEqual(value.values['UnitBaseAttackCritChance'], 0)
        self.assertEqual(value.values['UnitSpeedFillMax'], 100)
        self.assertEqual(value.values['UnitArmorRatingMod'], 100)
        self.assertEqual(value.values['UnitSuppressionRatingMod'], 100)
        self.assertEqual(value.values['UnitMaxMitigation'], 1)
        self.assertEqual(value.values['UnitBaseCritDamage'], 0)
        self.assertEqual(value.values['UnitBaseCritDamageNegate'], 0)
        self.assertEqual(value.values['ColiseumTimerDisplaySeconds'], 900)
        self.assertEqual(value.values['FeatureUnlockLevelTurnOrderDisplay'], 4)
        self.assertEqual(value.values['UnitHealthRecoveryPercentPerEncounter'], f32(.1))

    def test_native_strings_and_npc_constructor_values_are_complete(self):
        values = settings.resolve_combat_settings(metadata(), {}).values
        self.assertEqual(values['BattleBypassEvasionCheckCategory'], 'cannot_evade')
        self.assertEqual(values['HealthRecoveryImmunityTag'], 'health_recovery')
        self.assertEqual(values['BlackboardRecentDamageContextValue'], 'RECENT_DAMAGE_VALUE')
        self.assertEqual(values['BlackboardRecentRecoverContextValue'], 'RECENT_RECOVER_VALUE')
        self.assertEqual(values['AbilityAiSelfDispelEffectTag'], 'clearable_debuff')
        self.assertEqual(values['AbilityAiAllyDispelEffectTag'], 'clearable_debuff')
        self.assertEqual(values['AbilityAiEnemyDispelEffectTag'], 'clearable_buff')
        self.assertEqual(values['AbilityAiTargetLockEffectTag'], 'target_lock')
        self.assertEqual(tuple(values[key] for key in ('AbilityAiAOETargetThreshold',
            'AbilityAiSelfHealingHealthThreshold', 'AbilityAiTauntNumAlliesThreshold',
            'AbilityAiTeamHealingAlliesMedianHealthThreshold', 'AbilityAiTeamHealingAllyHealthThreshold',
            'AbilityAiTeamIgnoreKillAbilityTargetHealthThreshold', 'AbilityAiTeamKillAbilityTargetHealthThreshold')),
            (1, 50, 1, 70, 30, 50, 10))

    def test_actual_float_int_and_string_overrides_win_in_native_order(self):
        source = metadata(entry('unit-speed-fill-max', '1000'),
            entry('unit-base-resist-chance', '0.15'), entry('coliseum-timer-display-seconds', '  +1200\t'),
            entry('blackboard-recent-recover-context-value', 'ACTUAL_HEAL_KEY'),
            entry('AbilityAiAOETargetThreshold', '3'), entry('AbilityAiAOETargetThreshold', '4'))
        source[23] = [b'actual_segment']
        value = settings.resolve_combat_settings(source, {4: [entry('UnitSpeedFillMax', '2000'),
            entry('ColiseumTimerDisplaySeconds', '900'), entry('AbilityAiAOETargetThreshold', '2')]})
        self.assertEqual(value.values['UnitSpeedFillMax'], 2000)
        self.assertEqual(value.values['UnitBaseResistChance'], f32(.15))
        self.assertEqual(value.values['ColiseumTimerDisplaySeconds'], 900)
        self.assertEqual(value.values['BlackboardRecentRecoverContextValue'], 'ACTUAL_HEAL_KEY')
        self.assertEqual(value.values['AbilityAiAOETargetThreshold'], 2)
        self.assertEqual((value.version, value.metadata_version, value.segmented_content_version),
                         (VERSION, VERSION, 'actual_segment'))

    def test_exact_case_converter_does_not_normalize_ai_acronym(self):
        value = settings.resolve_combat_settings(metadata(
            entry('ability-ai-a-o-e-target-threshold', '5'),
            entry('ability-ai-aoe-target-threshold', '99')), {})
        self.assertEqual(value.values['AbilityAiAOETargetThreshold'], 5)
        self.assertEqual(settings.field_name('ability-ai-aoe-target-threshold'), 'AbilityAiAoeTargetThreshold')

    def test_all_three_read_apis_share_one_request_and_reapply_account_values(self):
        session = Session(metadata(entry('unit-speed-fill-max', '1000'),
            entry('unit-damage-mod-per-level-delta', '.01'), entry('reduce-coliseum-random', 'true'),
            entry('unrelated-full-secret-config', 'must-not-be-retained')))
        with patch.object(settings.time, 'monotonic', return_value=100):
            settings.read(session)
            settings.read_source_damage_settings(session)
            first = settings.read_combat_settings(session)
            session._initial = {4: [entry('unit-speed-fill-max', '1100')]}
            second = settings.read_combat_settings(session)
        self.assertEqual(len(session.calls), 1)
        self.assertEqual((first.values['UnitSpeedFillMax'], second.values['UnitSpeedFillMax']), (1000, 1100))
        self.assertNotIn('must-not-be-retained', repr(getattr(session, settings._CACHE)))

    def test_prior_source_only_schema_is_refetched_once_before_any_reader(self):
        session = Session(metadata(entry('unit-speed-fill-max', '1000')))
        old = settings.project_metadata(metadata()); old['schema'] = 6
        setattr(session, settings._CACHE, dict(loadedAt=100, metadata=old))
        with patch.object(settings.time, 'monotonic', return_value=100):
            settings.read(session)
            self.assertEqual(settings.read_combat_settings(session).values['UnitSpeedFillMax'], 1000)
            settings.read_source_damage_settings(session)
        self.assertEqual(len(session.calls), 1)
        self.assertEqual(getattr(session, settings._CACHE)['metadata']['schema'], 7)

    def test_actual_ai_and_condition_priority_overrides_are_retained_as_native_int32(self):
        names = ('OpponentPveAbilityAINodeChance', 'OpponentColiseumAbilityAINodeChance',
                 'ConditionPriorityDefaultExpirationValue', 'ConditionPriorityDefaultTriggerValue')
        for name in names:
            values = settings.resolve_combat_settings(metadata(entry(name, '17')), {}).values
            self.assertEqual(values[name], 17)
            with self.subTest(name=name), self.assertRaises(ValueError):
                settings.resolve_combat_settings(metadata(entry(name, '17.0')), {})

    def test_unique_stacking_line_boolean_follows_metadata_then_account_overrides(self):
        source = metadata(entry('use-unique-ability-stacking-line', 'true'))
        self.assertIs(settings.resolve_combat_settings(source, {}).values['UseUniqueAbilityStackingLine'], True)
        value = settings.resolve_combat_settings(source, {4: [entry('UseUniqueAbilityStackingLine', ' false ')]})
        self.assertIs(value.values['UseUniqueAbilityStackingLine'], False)
        with self.assertRaises(ValueError):
            settings.resolve_combat_settings(metadata(entry('use-unique-ability-stacking-line', '0')), {})

    def test_actual_decimal_exponents_override_the_allocation_zero_defaults(self):
        value = settings.resolve_combat_settings(metadata(entry('decimal-scale', '4'),
            entry('stat-decimal-scale', '8')), {4: [entry('decimal-scale', '5')]})
        self.assertEqual((value.values['DecimalScale'], value.values['StatDecimalScale']), (5, 8))

    def test_actual_overcharge_boolean_is_retained_and_account_override_wins(self):
        source = metadata(entry('era-overcharge-enabled', 'true'))
        self.assertIs(settings.resolve_combat_settings(source, {}).values['EraOverchargeEnabled'], True)
        values = settings.resolve_combat_settings(source, {4: [entry('EraOverchargeEnabled', ' false ')]}).values
        self.assertIs(values['EraOverchargeEnabled'], False)
        for value in ('0', '1', 'yes'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                settings.resolve_combat_settings(metadata(entry('era-overcharge-enabled', value)), {})

    def test_malformed_combat_fields_only_block_combat_owner(self):
        bad = [('unit-speed-fill-max', 'NaN'), ('unit-base-attack-crit-chance', '1_0'),
            ('coliseum-timer-display-seconds', '1.0'), ('coliseum-timer-display-seconds', '2147483648'),
            ('coliseum-timer-display-seconds', '-2147483649'), ('AbilityAiAOETargetThreshold', 'true'),
            ('health-recovery-immunity-tag', ''), ('blackboard-recent-damage-context-value', 'bad\nkey')]
        for key, raw in bad:
            with self.subTest(key=key, raw=raw):
                source = metadata(entry(key, raw))
                settings.resolve(source, {})
                settings.resolve_source_damage_settings(source, {})
                with self.assertRaises(ValueError):
                    settings.resolve_combat_settings(source, {})

    def test_missing_complete_metadata_or_wrong_version_never_uses_defaults(self):
        for source in ({}, {1: [], 10: [VERSION.encode()]}, metadata(version='0.41.2:unknown')):
            with self.subTest(source=source), self.assertRaises(ValueError):
                settings.resolve_combat_settings(source, {})
        with self.assertRaises(ValueError):
            settings.resolve_combat_settings(metadata(version='0.41.1:another'), {}, expected_metadata_version=VERSION)

    def test_record_values_cannot_be_changed_through_consumer_copy_and_survive_reload(self):
        retained = settings.resolve_combat_settings(metadata(), {})
        values = retained.values; values['UnitSpeedFillMax'] = 999
        self.assertEqual(retained.values['UnitSpeedFillMax'], 100)
        cls = settings.CombatSettings
        importlib.reload(settings)
        self.assertIs(settings.CombatSettings, cls)
        self.assertIsInstance(retained, settings.CombatSettings)
        self.assertEqual(deepcopy(retained), retained)
        self.assertEqual(settings.resolve_combat_settings(metadata(), {}), retained)


if __name__ == '__main__':
    unittest.main()
