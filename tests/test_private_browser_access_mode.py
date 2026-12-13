"""Portable marker/config tests: no Linux installer actions or live services."""
import contextlib
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / 'deploy/private-service/install.sh').read_text('utf-8')
EMBEDDED = SCRIPT.split("<<'PY_INSTALLER'\n", 1)[1].rsplit('\nPY_INSTALLER', 1)[0]
NS = {'__name__': '_browser_access_test'}
exec(compile(EMBEDDED, 'installer:browser-access-test', 'exec'), NS)
InstallError = NS['InstallError']


class BrowserAccessModeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name) / 'config'
        self.directory.mkdir()
        self.marker = self.directory / 'browser-access-mode.json'
        self.marker.write_bytes(b'{"schema":1,"mode":"open"}\n')

    def tearDown(self):
        self.temp.cleanup()

    @contextlib.contextmanager
    def filesystem(self, *, file_overrides=None, parent_overrides=None,
                   marker_overrides=None, missing_parent=None):
        # Windows cannot express POSIX root/0400 ownership. Use REAL file I/O,
        # inode identity and JSON bytes, with explicit POSIX security metadata.
        old_lstat, old_fstat = Path.lstat, os.fstat
        def attributes(info, **values):
            fields = {key: getattr(info, key) for key in
                      ('st_mode', 'st_uid', 'st_gid', 'st_size', 'st_nlink', 'st_dev', 'st_ino')}
            fields.update(values)
            return types.SimpleNamespace(**fields)
        def merged_fstat(fd):
            values = dict(st_uid=0, st_mode=stat.S_IFREG | 0o600)
            values.update(file_overrides or {})
            return attributes(old_fstat(fd), **values)
        def merged_lstat(path):
            if path == missing_parent:
                raise FileNotFoundError()
            info = old_lstat(path)
            if path in (self.directory, *self.directory.parents):
                values = dict(st_uid=0, st_mode=stat.S_IFDIR | 0o750)
                values.update(parent_overrides or {})
                return attributes(info, **values)
            if path == self.marker and marker_overrides:
                return attributes(info, **marker_overrides)
            return info
        with patch.dict(NS, CONFIG=self.directory), patch.object(Path, 'lstat', merged_lstat), \
                patch.object(NS['os'], 'fstat', merged_fstat):
            yield

    def test_open_owner_marker_is_read_only_and_repeated_deploy_reads_retain_choice(self):
        before = self.marker.read_bytes()
        for mode in (0o400, 0o600):
            with self.filesystem(file_overrides={'st_mode': stat.S_IFREG | mode}):
                self.assertEqual(NS['browser_access_mode'](), 'open')
                self.assertEqual(NS['browser_access_mode'](), 'open')
        self.assertEqual(self.marker.read_bytes(), before)

    def test_absent_marker_or_fresh_configuration_keeps_legacy_basic(self):
        self.marker.unlink()
        with self.filesystem():
            self.assertEqual(NS['browser_access_mode'](), 'basic')
        with self.filesystem(missing_parent=self.directory):
            self.assertEqual(NS['browser_access_mode'](), 'basic')

    def test_invalid_schema_duplicate_fields_or_oversize_never_falls_back(self):
        for raw in (b'', b'{', b'[]', b'null', b'\xff',
                    b'{"schema":true,"mode":"open"}',
                    b'{"schema":1.0,"mode":"open"}',
                    b'{"schema":2,"mode":"open"}',
                    b'{"schema":1,"mode":"basic"}',
                    b'{"schema":1,"mode":"Open"}',
                    b'{"schema":1,"mode":"open","extra":0}',
                    b'{"schema":1,"mode":"open","mode":"open"}',
                    b'{"schema":1,"mode":"open"}' + b' ' * 513):
            with self.subTest(raw=raw[:50]), self.filesystem():
                self.marker.write_bytes(raw)
                with self.assertRaises(InstallError):
                    NS['browser_access_mode']()

    def test_insecure_file_owner_mode_links_type_and_identity_are_refused(self):
        for overrides in ({'st_uid': 123}, {'st_nlink': 2}, {'st_size': 513},
                          {'st_mode': stat.S_IFREG | 0o644},
                          {'st_mode': stat.S_IFREG | 0o640},
                          {'st_mode': stat.S_IFREG | 0o200},
                          {'st_mode': stat.S_IFDIR | 0o600}, {'st_ino': -1}):
            with self.subTest(overrides=overrides), self.filesystem(file_overrides=overrides):
                with self.assertRaises(InstallError):
                    NS['browser_access_mode']()

    def test_symlink_or_writable_unowned_parent_is_refused_before_open(self):
        for values in ({'st_uid': 123}, {'st_mode': stat.S_IFDIR | 0o777},
                       {'st_mode': stat.S_IFLNK | 0o755}):
            with self.subTest(values=values), self.filesystem(parent_overrides=values), \
                    patch.object(NS['os'], 'open') as opened:
                with self.assertRaises(InstallError):
                    NS['browser_access_mode']()
                opened.assert_not_called()
        with self.filesystem(marker_overrides={'st_mode': stat.S_IFLNK | 0o600}):
            with self.assertRaises(InstallError):
                NS['browser_access_mode']()

    def test_final_open_is_nonblocking_no_follow_and_disappearing_marker_is_error(self):
        original = os.open
        with self.filesystem(), patch.object(NS['os'], 'open', wraps=original) as opened:
            self.assertEqual(NS['browser_access_mode'](), 'open')
            flags = opened.call_args.args[1]
            self.assertEqual(flags & getattr(os, 'O_NOFOLLOW', 0), getattr(os, 'O_NOFOLLOW', 0))
            self.assertEqual(flags & getattr(os, 'O_NONBLOCK', 0), getattr(os, 'O_NONBLOCK', 0))
        with self.filesystem(), patch.object(NS['os'], 'open', side_effect=FileNotFoundError):
            with self.assertRaises(InstallError):
                NS['browser_access_mode']()

    def test_open_snippet_changes_only_basic_gate_in_exact_two_app_locations(self):
        legacy = NS['nginx_snippet']().decode()
        opened = NS['nginx_snippet']('open').decode()
        self.assertEqual(opened, legacy.replace(
            '    auth_basic "Private companion";\n'
            '    auth_basic_user_file /etc/swgoh-companion/htpasswd;\n',
            '    auth_basic off;\n'))
        self.assertEqual(re.findall(r'location ([^{]+)\{', opened),
                         ['= /starwars ', '^~ /starwars/ '])
        self.assertEqual(opened.count('auth_basic off;'), 2)
        for forbidden in ('auth_basic_user_file', 'auth_request', 'Set-Cookie',
                          'location / ', 'listen ', 'owner', 'login'):
            self.assertNotIn(forbidden, opened)
        with self.assertRaises(InstallError):
            NS['nginx_snippet']('guess')

    def test_open_installer_does_not_read_hash_file_and_absent_uses_legacy_validation(self):
        class StopAtReadOnlyServiceCheck(Exception):
            pass
        with patch.dict(NS, browser_access_mode=lambda: 'open',
                        basic_records=unittest.mock.Mock(side_effect=AssertionError('must not read')),
                        service_identity=unittest.mock.Mock(side_effect=StopAtReadOnlyServiceCheck)):
            with self.assertRaises(StopAtReadOnlyServiceCheck):
                NS['install_locked']('bundle', 'digest', 'origin', '-', Path('.'), b'unit', b'requirements')
            NS['basic_records'].assert_not_called()
        with patch.dict(NS, browser_access_mode=lambda: 'basic',
                        basic_records=unittest.mock.Mock(side_effect=InstallError('legacy hash required'))):
            with self.assertRaisesRegex(InstallError, 'legacy hash required'):
                NS['install_locked']('bundle', 'digest', 'origin', '-', Path('.'), b'unit', b'requirements')
            NS['basic_records'].assert_called_once_with('-')

    def test_global_nginx_preflight_accepts_both_managed_variants_but_not_extra_routes(self):
        base = ('# configuration file /etc/nginx/nginx.conf:\nuser nginx-worker;\n'
                '# configuration file /etc/nginx/sites-enabled/active:\n'
                'server {\n include /etc/nginx/snippets/simcity.conf;\n}\n')
        pwd = types.ModuleType('pwd')
        pwd.getpwnam = lambda name: types.SimpleNamespace(pw_gid=123)
        grp = types.ModuleType('grp')
        for mode in ('basic', 'open'):
            configuration = (base + '# configuration file /etc/nginx/snippets/swgoh-companion-private.conf:\n'
                             + NS['nginx_snippet'](mode).decode())
            with self.subTest(mode=mode), patch.dict(sys.modules, pwd=pwd, grp=grp), \
                    patch.dict(NS, checked=lambda *args, **kwargs: configuration.encode()):
                self.assertEqual(NS['nginx_preflight'](Path('unused')), 123)
            for tampered in (configuration.replace('auth_basic off;', 'auth_basic "other";')
                             if mode == 'open' else configuration.replace('Private companion', 'other'),
                             configuration + '# configuration file /etc/nginx/conf.d/unknown.conf:\nlocation /starwars/ {}\n'):
                with patch.dict(sys.modules, pwd=pwd, grp=grp), \
                        patch.dict(NS, checked=lambda *args, **kwargs: tampered.encode()):
                    with self.assertRaises(InstallError):
                        NS['nginx_preflight'](Path('unused'))

    def test_marker_is_not_written_or_bundled_and_is_rechecked_before_configuration_transaction(self):
        self.assertEqual(SCRIPT.count("'browser-access-mode.json'"), 1)
        self.assertIn('if browser_access_mode() != access_mode:', SCRIPT)
        self.assertLess(SCRIPT.index('if browser_access_mode() != access_mode:'), SCRIPT.index('changes = ['))
        self.assertIn('nginx_snippet(access_mode)', SCRIPT)
        self.assertIn('if auth is not None:', SCRIPT)
        # Backend configuration, encrypted state and normal API safeguards are unchanged.
        env = NS['environment']('https://service.invalid').decode()
        self.assertIn('SWGOH_SERVER_MODE=1\n', env)
        self.assertIn('SWGOH_SESSION_KEY_FILE=/var/lib/swgoh-companion/keys/sessions.key\n', env)


if __name__ == '__main__':
    unittest.main()
