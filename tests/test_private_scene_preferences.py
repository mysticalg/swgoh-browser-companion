from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
from private_scene_preferences import PrivateScenePreferences, validate_scene_preferences

VIEW = 'swgoh-scene-view-v1'
VARIANT = 'swgoh-cantina-variant-v1'


class PrivateScenePreferenceTests(unittest.TestCase):
    def test_ship_hangar_is_only_an_additive_scene_enum_with_existing_private_storage(self):
        self.store.set_preference(VARIANT, 'classic')
        result = self.store.set_preference(VIEW, 'ship-hangar')
        self.assertEqual(result['values'], {VIEW: 'ship-hangar', VARIANT: 'classic'})
        self.assertEqual(PrivateScenePreferences(self.env).read(), result)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.directory = self.base / 'private-state'
        self.env = dict(SWGOH_SERVER_MODE='1', SWGOH_PUBLIC_ORIGIN='https://example.invalid',
                        SWGOH_PRIVATE_DATA_DIR=str(self.directory))
        self.store = PrivateScenePreferences(self.env)

    def tearDown(self):
        self.temp.cleanup()

    def test_empty_read_has_no_default_capability_and_creates_nothing(self):
        self.assertEqual(self.store.read(), dict(schema=1, values={}))
        self.assertFalse(self.directory.exists())
        self.assertEqual(self.store.update({}), dict(schema=1, values={}))
        self.assertFalse(self.directory.exists())

    def test_append_reopen_preserves_both_fixed_enums_and_only_one_private_file(self):
        self.store.set_preference(VIEW, 'roster-room')
        value = self.store.set_preference(VARIANT, 'classic')
        self.assertEqual(value, dict(schema=1, values={VIEW: 'roster-room', VARIANT: 'classic'}))
        self.assertEqual(PrivateScenePreferences(self.env).read(), value)
        self.assertEqual(sorted(path.name for path in self.directory.iterdir()), ['scene-preferences.json'])
        self.assertNotIn('account', self.store.path.read_text())

    def test_import_seed_merges_only_missing_values_without_overwriting_explicit_classic(self):
        self.store.set_preference(VARIANT, 'classic')
        result = self.store.update({VIEW: 'roster-room', VARIANT: 'modern'}, overwrite=False)
        self.assertEqual(result['values'], {VIEW: 'roster-room', VARIANT: 'classic'})
        with patch('private_scene_preferences.os.replace') as replace:
            self.store.update({VARIANT: 'classic'})
            replace.assert_not_called()

    def test_unknown_secret_account_history_and_malformed_values_are_rejected_before_write(self):
        for value in [None, [], {'session': 'secret'}, {'account': '111222333'}, {'history': []}, {'values': {}},
                      {VIEW: 'Cantina'}, {VARIANT: 'Modern'}, {VIEW: True}, {VIEW: {}}, {VARIANT: 'classic\n'}, {7: 'cantina'}]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.store.update(value)
        self.assertFalse(self.directory.exists())
        with self.assertRaises(ValueError):
            self.store.update({VIEW: 'cantina'}, overwrite=1)

    def test_local_mode_and_relative_root_are_refused(self):
        for changes in [dict(SWGOH_SERVER_MODE='0'), dict(SWGOH_PRIVATE_DATA_DIR='relative')]:
            with self.assertRaises(ValueError):
                PrivateScenePreferences({**self.env, **changes})

    def test_application_and_additional_web_roots_are_refused(self):
        app = Path(__file__).resolve().parents[1]
        with self.assertRaises((ValueError, RuntimeError)):
            PrivateScenePreferences({**self.env, 'SWGOH_PRIVATE_DATA_DIR': str(app / 'dist' / 'private')})
        with self.assertRaises(ValueError):
            PrivateScenePreferences(self.env, web_roots=[self.base])

    def test_atomic_failure_keeps_previous_file_and_cleans_temporary(self):
        self.store.set_preference(VIEW, 'cantina')
        before = self.store.path.read_bytes()
        with patch('private_scene_preferences.os.replace', side_effect=OSError('simulated failure')):
            with self.assertRaises(OSError):
                self.store.set_preference(VIEW, 'roster-room')
        self.assertEqual(self.store.path.read_bytes(), before)
        self.assertEqual([path.name for path in self.directory.iterdir()], ['scene-preferences.json'])

    def test_malformed_or_unknown_existing_file_is_not_overwritten(self):
        self.directory.mkdir(mode=0o700)
        for raw in ['{"schema":1,"values":{},"session":"secret"}',
                    '{"schema":1,"values":{"token":"secret"}}',
                    '{"schema":1,"values":{},"schema":1}', '{"schema":true,"values":{}}',
                    '{"schema":1,"values":', ' ' * 4097]:
            self.store.path.write_text(raw)
            self.store.path.chmod(0o600)
            with self.assertRaises(ValueError):
                self.store.read()
            with self.assertRaises(ValueError):
                self.store.set_preference(VIEW, 'cantina')
            self.assertEqual(self.store.path.read_text(), raw)

    def test_threaded_instances_serialize_merges_without_losing_other_key(self):
        stores = [PrivateScenePreferences(self.env) for _ in range(8)]
        def write(index):
            key, value = (VIEW, 'roster-room') if index % 2 else (VARIANT, 'modern')
            return stores[index % 8].set_preference(key, value)
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(write, range(80)))
        self.assertEqual(self.store.read()['values'], {VIEW: 'roster-room', VARIANT: 'modern'})

    @unittest.skipUnless(os.name == 'posix', 'POSIX ownership/mode semantics')
    def test_permissions_are_private_and_insecure_existing_modes_are_refused(self):
        self.store.set_preference(VIEW, 'cantina')
        self.assertEqual(stat.S_IMODE(self.directory.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(self.store.path.stat().st_mode), 0o600)
        self.store.path.chmod(0o644)
        with self.assertRaises(ValueError):
            self.store.read()
        self.store.path.chmod(0o600)
        self.directory.chmod(0o755)
        with self.assertRaises(ValueError):
            self.store.read()
        self.directory.chmod(0o700)

    def test_symlinked_directory_file_and_ancestor_are_refused(self):
        target = self.base / 'actual'
        target.mkdir(mode=0o700)
        link = self.base / 'linked'
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest('Symlinks unavailable for this Windows test account')
        with self.assertRaises(ValueError):
            PrivateScenePreferences({**self.env, 'SWGOH_PRIVATE_DATA_DIR': str(link)})
        with self.assertRaises(ValueError):
            PrivateScenePreferences({**self.env, 'SWGOH_PRIVATE_DATA_DIR': str(link / 'child')})
        self.directory.mkdir(mode=0o700)
        actual_file = target / 'private.json'
        actual_file.write_text('{"schema":1,"values":{}}')
        actual_file.chmod(0o600)
        self.store.path.symlink_to(actual_file)
        with self.assertRaises(ValueError):
            self.store.read()
        with self.assertRaises(ValueError):
            self.store.set_preference(VIEW, 'cantina')

    def test_unexpected_directory_file_type_is_refused(self):
        self.directory.mkdir(mode=0o700)
        self.store.path.mkdir()
        with self.assertRaises((ValueError, OSError)):
            self.store.read()
        if os.name == 'posix':
            self.store.path.rmdir()
            os.mkfifo(self.store.path, 0o600)
            with self.assertRaises(ValueError):
                self.store.read()


if __name__ == '__main__':
    unittest.main()
