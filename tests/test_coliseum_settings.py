"""Native reflection mapping, constructor defaults and bounded metadata reads."""
from test_coliseum_upgrades import setUpModule
from copy import deepcopy
import importlib
import json
import unittest
from unittest.mock import patch

import coliseum_settings as settings
import coliseum_configuration as configuration
from protocol import decode, field, first, text


VERSION = configuration.DATA_VERSION


def entry(key, value):
    return field(1, key) + field(2, value)


def metadata(*entries, version=VERSION):
    return {1: list(entries) or [entry('an-unrelated-native-field', 'fixture-unused-value')], 10: [version.encode()]}


class Session:
    def __init__(self, response):
        self.response = response; self._initial = {}; self.calls = []

    def rpc(self, service, method, request):
        self.calls.append((service, method, request))
        return deepcopy(self.response)


class ColiseumSettings(unittest.TestCase):
    def test_native_hyphen_converter_preserves_acronym_case(self):
        pairs = {'reduce-coliseum-random': 'ReduceColiseumRandom',
                 'player-auto-targeting-tactic-type': 'PlayerAutoTargetingTacticType',
                 'player-auto-targeting-weight-set-i-d': 'PlayerAutoTargetingWeightSetID',
                 'player-auto-targeting-weight-set-ID': 'PlayerAutoTargetingWeightSetID',
                 'PlayerAutoTargetingWeightSetID': 'PlayerAutoTargetingWeightSetID',
                 'player-auto-targeting-weight-set-id': 'PlayerAutoTargetingWeightSetId',
                 '--reduce--coliseum--random-': 'ReduceColiseumRandom'}
        for key, expected in pairs.items():
            with self.subTest(key=key):
                self.assertEqual(settings.field_name(key), expected)

    def test_constructor_defaults_require_valid_complete_metadata(self):
        constants = settings.resolve(metadata(), {})
        self.assertEqual(constants, configuration.NativeConstants(VERSION, 'TARGET_FIXED_SLOT', 'default_pve', False))
        for missing in (None, {}, {10: [VERSION.encode()]}, {1: []}, {1: [], 10: [VERSION.encode()]}):
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                settings.resolve(missing, {})

    def test_global_settings_then_held_account_overrides_win(self):
        source = metadata(entry('reduce-coliseum-random', 'true'),
                          entry('player-auto-targeting-tactic-type', 'TARGET_RANDOM_WEIGHTED_SWITCH'),
                          entry('player-auto-targeting-weight-set-i-d', 'global_native_weights'))
        initial = {4: [entry('reduce-coliseum-random', 'False'),
                       entry('PlayerAutoTargetingWeightSetID', 'account_native_weights')]}
        constants = settings.resolve(source, initial)
        self.assertFalse(constants.reduce_coliseum_random)
        self.assertEqual(constants.player_auto_targeting_tactic_type, 'TARGET_RANDOM_WEIGHTED_SWITCH')
        self.assertEqual(constants.player_auto_targeting_weight_set_id, 'account_native_weights')

    def test_raw_key_aliases_and_duplicate_keys_preserve_native_list_order(self):
        source = metadata(entry('reduce-coliseum-random', 'true'),
                          entry('ReduceColiseumRandom', 'false'),
                          entry('reduce-coliseum-random', 'true'))
        self.assertTrue(settings.resolve(source, {}).reduce_coliseum_random)
        self.assertFalse(settings.resolve(source, {4: [entry('ReduceColiseumRandom', 'false')]}).reduce_coliseum_random)

    def test_lowercase_id_suffix_does_not_match_uppercase_native_ID_field(self):
        source = metadata(entry('player-auto-targeting-weight-set-id', 'must_not_match'),
                          entry('reducecoliseumrandom', 'true'))
        constants = settings.resolve(source, {})
        self.assertEqual(constants.player_auto_targeting_weight_set_id, 'default_pve')
        self.assertFalse(constants.reduce_coliseum_random)

    def test_native_boolean_whitespace_null_trim_and_enum_exact_length(self):
        source = metadata(entry('reduce-coliseum-random', '\0 \tTrUe\r\0'),
                          entry('player-auto-targeting-tactic-type', 'target_random_weighted_switch'))
        constants = settings.resolve(source, {})
        self.assertTrue(constants.reduce_coliseum_random)
        self.assertEqual(constants.player_auto_targeting_tactic_type, 'TARGET_RANDOM_WEIGHTED_SWITCH')
        for value in ('TARGET_FIXED_SLOT ', ' TARGET_FIXED_SLOT', '3', 'UNKNOWN_TACTIC'):
            with self.subTest(tactic=value), self.assertRaises(ValueError):
                settings.resolve(metadata(entry('player-auto-targeting-tactic-type', value)), {})

    def test_malformed_known_booleans_or_strings_are_not_silently_defaulted(self):
        for value in ('1', '0', 'yes', '', 'tr\0ue', '\x1ctrue', 'fal\u017fe'):
            with self.subTest(boolean=value), self.assertRaises(ValueError):
                settings.resolve(metadata(entry('reduce-coliseum-random', value)), {})
        with self.assertRaises(ValueError):
            settings.resolve(metadata(entry('player-auto-targeting-weight-set-i-d', '')), {})
        # A later valid override does not turn malformed input into proof.
        with self.assertRaises(ValueError):
            settings.resolve(metadata(entry('reduce-coliseum-random', 'maybe')),
                             {4: [entry('reduce-coliseum-random', 'true')]})

    def test_settings_data_hash_can_differ_without_relabeling_pinned_projection(self):
        current = '0.41.1:new_configuration_data_hash'
        selected = settings.project_metadata(metadata(entry('reduce-coliseum-random', 'true'), version=current))
        constants = settings.resolve(selected, {})
        self.assertEqual(selected['metadataVersion'], current)
        self.assertEqual(constants.version, VERSION)
        self.assertTrue(constants.reduce_coliseum_random)
        with self.assertRaises(ValueError):
            settings.resolve(selected, {}, expected_metadata_version=VERSION)
        self.assertEqual(settings.resolve(selected, {}, expected_metadata_version=current), constants)
        for version in ('', '0.41.2:different_client', '0.41.1u2:unverified_base', 'unexpected', '0.41.1:bad version'):
            with self.subTest(version=version), self.assertRaises(ValueError):
                settings.resolve(metadata(version=version), {})

    def test_incomplete_or_malformed_metadata_and_override_records_fail(self):
        invalid = [{1: [entry('x', 'y')]}, {1: [b'\x80'], 10: [VERSION.encode()]},
                   {1: [entry('x', 'y')], 10: [VERSION.encode(), VERSION.encode()]},
                   {1: [field(1, 'missing-value')], 10: [VERSION.encode()]},
                   {'schema': 1, 'kind': 'coliseum-selected-settings', 'metadataVersion': VERSION,
                    'entryCount': 0, 'entries': ()}]
        for source in invalid:
            with self.subTest(source=source), self.assertRaises(ValueError):
                settings.resolve(source, {})
        with self.assertRaises(ValueError):
            settings.resolve(metadata(), {4: [b'\x80']})
        with self.assertRaises(ValueError):
            settings.resolve(metadata(entry('player-auto-targeting-weight-\u017fet-ID', 'unverified_unicode_key')), {})
        with self.assertRaises(ValueError):
            settings.resolve(metadata(), None)

    def test_bounded_read_uses_existing_client_specs_and_caches_selected_fields_only(self):
        response = metadata(entry('unrelated-full-config', 'fixture-unused-value'),
                            entry('reduce-coliseum-random', 'true'))
        session = Session(response)
        with patch.object(settings.time, 'monotonic', return_value=100):
            self.assertTrue(settings.read(session).reduce_coliseum_random)
            session._initial = {4: [entry('reduce-coliseum-random', 'false')]}
            self.assertFalse(settings.read(session).reduce_coliseum_random)
        self.assertEqual(len(session.calls), 1)
        service, method, payload = session.calls[0]
        self.assertEqual((service, method), ('ContentRpc', 'GetMetadata'))
        request = decode(payload); specs = decode(first(request, 1))
        self.assertEqual(first(request, 2), 1)
        self.assertEqual((text(specs, 2), text(specs, 13), text(specs, 14), text(specs, 15)),
                         ('StandaloneWindows64', '0.41.1', '0.41.2125546', 'ROW'))
        cached = getattr(session, settings._CACHE)
        self.assertNotIn('fixture-unused-value', json.dumps(cached))
        self.assertNotIn('unrelated-full-config', json.dumps(cached))
        self.assertEqual(cached['metadata']['metadataVersion'], VERSION)
        self.assertEqual(cached['metadata']['entryCount'], 2)
        with patch.object(settings.time, 'monotonic', return_value=3701):
            settings.read(session)
        self.assertEqual(len(session.calls), 2)

    def test_selected_plain_cache_survives_idle_module_reload(self):
        session = Session(metadata(entry('reduce-coliseum-random', 'true')))
        with patch.object(settings.time, 'monotonic', return_value=100):
            constants = settings.read(session)
            importlib.reload(settings)
            self.assertEqual(settings.read(session), constants)
        self.assertEqual(len(session.calls), 1)


if __name__ == '__main__':
    unittest.main()
