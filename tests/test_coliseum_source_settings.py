"""Additional source-damage settings share selected metadata/cache provenance."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
import unittest
from unittest.mock import patch

import coliseum_settings as settings
from journey_damage import f32
from test_coliseum_settings import metadata, entry, Session, VERSION


class SourceSettings(unittest.TestCase):
    def test_constructor_scalar_defaults_and_table_ids_are_explicit(self):
        value = settings.resolve_source_damage_settings(metadata(), {})
        self.assertEqual((value.level_delta_max, value.level_delta_min, value.per_level_delta), (1, 0, 0))
        self.assertEqual((value.era_level_delta_max, value.era_level_delta_min, value.per_era_level_delta), (1, 0, 0))
        self.assertFalse(value.era_level_delta_table_enabled)
        self.assertFalse(value.relic_level_delta_enabled)
        self.assertEqual((value.era_level_delta_table_id, value.relic_level_delta_table_id),
                         ('era-level-delta', 'relic-level-delta'))

    def test_actual_global_single_values_then_account_overrides_preserve_float32(self):
        source = metadata(entry('unit-damage-mod-per-era-level-delta', '0.15'),
                          entry('unit-damage-mod-level-delta-min', '-0.5'),
                          entry('unit-damage-mod-per-level-delta', '1.25e-2'),
                          entry('era-level-delta-table-enabled', 'true'),
                          entry('relic-level-delta-enabled', 'true'))
        value = settings.resolve_source_damage_settings(source,
            {4: [entry('UnitDamageModPerLevelDelta', '0.025'), entry('relic-level-delta-enabled', 'false')]})
        self.assertEqual(value.per_era_level_delta, f32(.15))
        self.assertEqual(value.per_level_delta, f32(.025))
        self.assertEqual(value.level_delta_min, -.5)
        self.assertTrue(value.era_level_delta_table_enabled)
        self.assertFalse(value.relic_level_delta_enabled)

    def test_both_settings_apis_share_one_read_and_reapply_account_source_overrides(self):
        response = metadata(entry('unit-damage-mod-per-level-delta', '0.01'))
        response[23] = [b'actual_segmented_content_version']
        session = Session(response)
        with patch.object(settings.time, 'monotonic', return_value=100):
            settings.read(session)
            value = settings.read_source_damage_settings(session)
            self.assertEqual(value.per_level_delta, f32(.01))
            self.assertEqual(value.segmented_content_version, 'actual_segmented_content_version')
            session._initial = {4: [entry('unit-damage-mod-per-level-delta', '0.02')]}
            self.assertEqual(settings.read_source_damage_settings(session).per_level_delta, f32(.02))
        self.assertEqual(len(session.calls), 1)
        self.assertEqual(getattr(session, settings._CACHE)['metadata']['segmentedContentVersion'],
                         'actual_segmented_content_version')

    def test_old_three_field_schema_cache_is_invalidated_once_without_account_read(self):
        session = Session(metadata(entry('unit-damage-mod-per-level-delta', '0.01')))
        old = settings.project_metadata(metadata())
        old['schema'] = 1
        setattr(session, settings._CACHE, dict(loadedAt=100, metadata=deepcopy(old)))
        with patch.object(settings.time, 'monotonic', return_value=100):
            settings.read(session)
            value = settings.read_source_damage_settings(session)
        self.assertEqual(value.per_level_delta, f32(.01))
        self.assertEqual(len(session.calls), 1)
        self.assertEqual(getattr(session, settings._CACHE)['metadata']['schema'], settings._SCHEMA)

    def test_invalid_source_setting_blocks_only_its_owner_and_never_becomes_zero(self):
        for raw in ('not-a-number', 'NaN', 'Infinity', '1_0', '0,01', '1e1000'):
            with self.subTest(value=raw):
                source = metadata(entry('unit-damage-mod-per-level-delta', raw))
                self.assertEqual(settings.resolve(source, {}).player_auto_targeting_tactic_type, 'TARGET_FIXED_SLOT')
                with self.assertRaises(ValueError):
                    settings.resolve_source_damage_settings(source, {})
        with self.assertRaises(ValueError):
            settings.resolve_source_damage_settings(metadata(entry('era-level-delta-table-enabled', 'yes')), {})

    def test_segmented_content_is_optional_bounded_public_provenance(self):
        self.assertIsNone(settings.project_metadata(metadata())['segmentedContentVersion'])
        source = metadata(); source[23] = [b'one', b'two']
        with self.assertRaises(ValueError):
            settings.project_metadata(source)


if __name__ == '__main__':
    unittest.main()
