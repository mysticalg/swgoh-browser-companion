"""Installer source/pure validation tests. Never run its main or Linux actions."""
import hashlib
import io
import os
from pathlib import Path
import re
import sys
import tarfile
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / 'deploy/private-service/install.sh'
SCRIPT = INSTALLER.read_text('utf-8')
EMBEDDED = SCRIPT.split("<<'PY_INSTALLER'\n", 1)[1].rsplit('\nPY_INSTALLER', 1)[0]
NAMESPACE = {'__name__': '_private_deploy_test'}
exec(compile(EMBEDDED, str(INSTALLER) + ':embedded', 'exec'), NAMESPACE)
InstallError = NAMESPACE['InstallError']


class PrivateDeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    @unittest.skipUnless(os.name == 'posix', 'POSIX directory traversal semantics')
    def test_service_group_can_traverse_release_parent_under_private_umask(self):
        releases = self.directory / 'releases'
        previous_mask = os.umask(0o077)
        try:
            with patch.object(NAMESPACE['os'], 'chown') as chown:
                NAMESPACE['prepare_release_parent'](releases, 123)
                self.assertEqual(releases.stat().st_mode & 0o777, 0o750)
                chown.assert_called_once_with(releases, 0, 123)
            # An earlier failed install can have left this managed parent0700.
            releases.chmod(0o700)
            with patch.object(NAMESPACE['os'], 'chown'):
                NAMESPACE['prepare_release_parent'](releases, 123)
                self.assertEqual(releases.stat().st_mode & 0o777, 0o750)
        finally:
            os.umask(previous_mask)

    @unittest.skipUnless(os.name == 'posix', 'Linux socket restart semantics')
    def test_port_probe_rejects_live_listener_but_accepts_stopped_time_wait(self):
        import socket
        with socket.socket() as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind(('127.0.0.1', 0)); listener.listen(1)
            address = listener.getsockname()
            with self.assertRaises(InstallError): NAMESPACE['probe_service_port'](address)
            with socket.create_connection(address) as client:
                accepted, _ = listener.accept()
                accepted.close()  # Server actively closes, retaining normal TIME_WAIT.
                self.assertEqual(client.recv(1), b'')
        NAMESPACE['probe_service_port'](address)

    def bundle(self, extra=(), *, required=True):
        target = self.directory / 'bundle.tar'
        with tarfile.open(target, 'w') as archive:
            if required:
                for name in sorted(NAMESPACE['REQUIRED']):
                    raw = b'{}' if name.endswith('.json') else b'fixture source'
                    item = tarfile.TarInfo(name); item.mode = 0o644; item.size = len(raw)
                    archive.addfile(item, io.BytesIO(raw))
            for item, raw in extra:
                archive.addfile(item, io.BytesIO(raw) if raw is not None else None)
        return target, hashlib.sha256(target.read_bytes()).hexdigest()

    def item(self, name, raw=b'fixture', *, kind=tarfile.REGTYPE, linkname='', mode=0o644):
        item = tarfile.TarInfo(name); item.mode = mode; item.type = kind; item.linkname = linkname
        item.size = len(raw) if kind == tarfile.REGTYPE else 0
        return item, raw if kind == tarfile.REGTYPE else None

    def test_embedded_python_compiles_and_wrapper_passes_quoted_argv(self):
        compile(EMBEDDED, str(INSTALLER), 'exec')
        self.assertTrue(SCRIPT.startswith('#!/usr/bin/env bash\n'))
        self.assertIn('set -Eeuo pipefail', SCRIPT)
        self.assertIn('umask 077', SCRIPT)
        self.assertIn('[[ $# -ne 4 ]]', SCRIPT)
        self.assertIn('exec python3 - "$1" "$2" "$3" "$4" "$SCRIPT_DIR"', SCRIPT)
        self.assertIn("sys.version_info < (3, 12)", SCRIPT)
        for unsafe in ('shell=True', 'eval(', 'eval ', 'rsync --delete', 'rm -rf', 'extractall(', 'tar -x'):
            self.assertNotIn(unsafe, SCRIPT)

    def test_valid_bundle_hash_and_manual_extraction_into_only_new_isolated_release(self):
        bundle, digest = self.bundle([self.item('app/helper/catalogue.json.gz')])
        release = self.directory / 'release'
        with NAMESPACE['verified_bundle'](bundle, digest.upper()) as (archive, members):
            NAMESPACE['extract_app'](archive, members, release)
        actual = {path.relative_to(release).as_posix() for path in release.rglob('*') if path.is_file()}
        self.assertEqual(actual, NAMESPACE['REQUIRED'] | {'app/helper/catalogue.json.gz'})
        with NAMESPACE['verified_bundle'](bundle, digest) as (archive, members):
            with self.assertRaises(InstallError): NAMESPACE['extract_app'](archive, members, release)

    def test_hash_mismatch_and_bad_digest_do_not_extract(self):
        bundle, digest = self.bundle()
        for value in ('a' * 64, '../escape', digest + '\n'):
            with self.subTest(value=value):
                with self.assertRaises(InstallError):
                    with NAMESPACE['verified_bundle'](bundle, value): self.fail('Unverified bundle accepted')
        self.assertFalse((self.directory / 'release').exists())

    def test_replacement_of_source_after_verification_does_not_change_held_archive(self):
        bundle, digest = self.bundle()
        with NAMESPACE['verified_bundle'](bundle, digest) as (archive, members):
            bundle.write_bytes(b'changed after verification')
            NAMESPACE['extract_app'](archive, members, self.directory / 'release')
        self.assertTrue((self.directory / 'release/app/helper/server.py').is_file())

    def test_missing_required_payload_is_rejected(self):
        bundle, digest = self.bundle(required=False)
        with self.assertRaises(InstallError):
            with NAMESPACE['verified_bundle'](bundle, digest): self.fail('Missing files accepted')

    def test_path_traversal_absolute_noncanonical_and_unowned_paths_rejected(self):
        for name in ('../escape', '/etc/passwd', 'app/helper/../../escape', './app/helper/x.py', 'app//helper/x.py', 'app\\helper\\x.py', 'other/file', 'app/assets/other.json', 'app/helper/a\nb.py'):
            bundle, digest = self.bundle([self.item(name)])
            with self.subTest(name=name):
                with self.assertRaises(InstallError):
                    with NAMESPACE['verified_bundle'](bundle, digest): self.fail('Unsafe member accepted')
        self.assertFalse((self.directory / 'escape').exists())

    def test_symlinks_hardlinks_devices_and_setuid_are_rejected_even_when_internal(self):
        cases = [self.item('app/helper/link', kind=tarfile.SYMTYPE, linkname='server.py'),
                 self.item('app/helper/link', kind=tarfile.LNKTYPE, linkname='app/helper/server.py'),
                 self.item('app/helper/device', kind=tarfile.CHRTYPE),
                 self.item('app/helper/suid.py', mode=0o4755)]
        for item in cases:
            bundle, digest = self.bundle([item])
            with self.assertRaises(InstallError):
                with NAMESPACE['verified_bundle'](bundle, digest): self.fail('Unsafe type accepted')

    def test_private_state_and_duplicate_members_never_enter_bundle(self):
        for name in ('app/helper/.env', 'app/helper/sessions.key', 'app/dist/migration-private.pem',
                     'app/helper/history.jsonl', 'app/helper/telemetry.sqlite3', 'app/helper/credentials.json',
                     'app/helper/sessions.json.gz', 'app/helper/__pycache__/x.pyc', 'app/dist/.git/config', 'app/helper/server.py'):
            bundle, digest = self.bundle([self.item(name)])
            with self.subTest(name=name):
                with self.assertRaises(InstallError):
                    with NAMESPACE['verified_bundle'](bundle, digest): self.fail('State/duplicate accepted')

    def test_file_directory_collision_and_expanded_bound_are_rejected(self):
        bundle, digest = self.bundle([self.item('app/helper/nested'), self.item('app/helper/nested/file.py')])
        with self.assertRaises(InstallError):
            with NAMESPACE['verified_bundle'](bundle, digest): self.fail('Collision accepted')
        bundle, digest = self.bundle()
        old = NAMESPACE['MAX_BUNDLE_BYTES']; NAMESPACE['MAX_BUNDLE_BYTES'] = 10
        try:
            with self.assertRaises(InstallError):
                with NAMESPACE['verified_bundle'](bundle, digest): self.fail('Oversize accepted')
        finally:
            NAMESPACE['MAX_BUNDLE_BYTES'] = old

    def test_canonical_origin_acceptance_and_shell_config_injection_rejection(self):
        for origin in ('https://service.invalid', 'https://service.invalid:443', 'https://127.0.0.1', 'https://[::1]'):
            self.assertEqual(NAMESPACE['origin_value'](origin), origin)
        for origin in ('http://service.invalid', 'https://service.invalid/starwars/', 'https://service.invalid/',
                       'https://user:password@service.invalid', 'https://service.invalid:8443',
                       'https://service.invalid?x=1', 'https://service.invalid#x',
                       'https://service.invalid\nSWGOH_AUTOMATION_ENABLED=1', 'https://service.invalid;id',
                       'https://$(id).invalid', 'https://`id`.invalid', 'https://bad..invalid'):
            with self.subTest(origin=origin):
                with self.assertRaises(InstallError): NAMESPACE['origin_value'](origin)

    def test_auth_requires_only_sha512_crypt_records_without_printing_or_hashing_plaintext(self):
        path = self.directory / 'auth'
        record = 'operator:$6$localsalt$' + 'A' * 86
        path.write_text(record + '\n', 'ascii')
        self.assertEqual(NAMESPACE['basic_records'](path), (record + '\n').encode())
        for raw in ('operator:plaintext', 'operator:$2b$not-supported', record + '\n' + record,
                    'bad user:$6$localsalt$' + 'A' * 86, record + ':extra', ''):
            path.write_text(raw, 'ascii')
            with self.assertRaises(InstallError): NAMESPACE['basic_records'](path)

    def test_site_change_is_one_adjacent_include_and_preserves_every_other_byte(self):
        original = b'# existing configuration\nserver {\n    listen 443 ssl;\n    include /etc/nginx/snippets/simcity.conf; # keep this\n    location /other/ { try_files $uri =404; }\n}\n'
        result = NAMESPACE['patched_site'](original)
        include = b'    include /etc/nginx/snippets/swgoh-companion-private.conf;\n'
        self.assertEqual(result.replace(include, b'', 1), original)
        self.assertEqual(result.count(include), 1)
        self.assertEqual(NAMESPACE['patched_site'](result), result)
        anchor = result.index(b' # keep this\n') + len(b' # keep this\n')
        self.assertEqual(result[anchor:anchor + len(include)], include)
        crlf = original.replace(b'\n', b'\r\n')
        self.assertEqual(NAMESPACE['patched_site'](crlf).replace(include.replace(b'\n', b'\r\n'), b'', 1), crlf)

    def test_unknown_route_ambiguous_anchor_or_location_context_is_refused(self):
        for source in ('server {\n include snippets/simcity.conf;\n location /starwars/ {}\n}\n',
                       'server {\n include snippets/simcity.conf;\n include snippets/other-simcity.conf;\n}\n',
                       'server { location /x/ {\n include snippets/simcity.conf;\n}}\n',
                       'http {\n include snippets/simcity.conf;\n}\n', 'server {}\n',
                       'server {\n include snippets/simcity.conf;\n # unrelated\n include /etc/nginx/snippets/swgoh-companion-private.conf;\n}\n'):
            with self.subTest(source=source):
                with self.assertRaises(InstallError): NAMESPACE['patched_site'](source.encode())

    def test_every_private_location_has_auth_no_store_noindex_and_exact_loopback_proxy(self):
        snippet = NAMESPACE['nginx_snippet']().decode()
        locations = re.findall(r'location [^{]+\{([^}]+)\}', snippet)
        self.assertEqual(len(locations), 2)
        self.assertIn('location ^~ /starwars/', snippet)
        self.assertIn('location = /starwars ', snippet)
        for location in locations:
            for expected in ('auth_basic "Private companion";', 'auth_basic_user_file /etc/swgoh-companion/htpasswd;',
                             'access_log off;', '"private, no-store" always;', '"noindex, nofollow, noarchive" always;',
                             'proxy_set_header Host 127.0.0.1:18865;',
                             'proxy_set_header Authorization "";', 'proxy_buffering off;', 'proxy_request_buffering off;'):
                self.assertIn(expected, location)
            self.assertNotRegex(location, r'\bauth_basic\s+off|\breturn\b|\brewrite\b')
        self.assertIn('proxy_pass http://127.0.0.1:18865/__companion_entry;',locations[0])
        self.assertIn('proxy_pass http://127.0.0.1:18865/;',locations[1])
        self.assertNotIn('listen', snippet)

    def test_environment_is_read_only_and_all_keys_data_are_outside_release(self):
        env = NAMESPACE['environment']('https://service.invalid').decode()
        values = dict(line.split('=', 1) for line in env.splitlines())
        self.assertEqual(values, dict(SWGOH_SERVER_MODE='1', SWGOH_PUBLIC_ORIGIN='https://service.invalid',
                         SWGOH_PORT='18865', SWGOH_PRIVATE_DATA_DIR='/var/lib/swgoh-companion/state',
                         SWGOH_SESSION_KEY_FILE='/var/lib/swgoh-companion/keys/sessions.key',
                         SWGOH_MIGRATION_KEY_FILE='/var/lib/swgoh-companion/keys/migration-private.pem', SWGOH_AUTOMATION_ENABLED='0'))
        self.assertEqual((ROOT / 'deploy/private-service/requirements.txt').read_text().strip(), 'cryptography==50.0.2')

    def test_global_nginx_audit_rejects_other_routes_and_duplicate_includes(self):
        base = '# configuration file /etc/nginx/nginx.conf:\nuser nginx-worker;\n# configuration file /etc/nginx/sites-enabled/active:\nserver {\n include /etc/nginx/snippets/simcity.conf;\n}\n'
        pwd = types.ModuleType('pwd'); pwd.getpwnam = lambda name: types.SimpleNamespace(pw_gid=123)
        grp = types.ModuleType('grp'); grp.getgrnam = lambda name: types.SimpleNamespace(gr_gid=456)
        old = NAMESPACE['checked']
        try:
            with patch.dict(sys.modules, {'pwd': pwd, 'grp': grp}):
                NAMESPACE['checked'] = lambda *args, **kwargs: base.encode()
                self.assertEqual(NAMESPACE['nginx_preflight'](Path('unused')), 123)
                owned = base + '# configuration file /etc/nginx/snippets/swgoh-companion-private.conf:\n' + NAMESPACE['nginx_snippet']().decode()
                NAMESPACE['checked'] = lambda *args, **kwargs: owned.encode()
                self.assertEqual(NAMESPACE['nginx_preflight'](Path('unused')), 123)
                for extra in ('# configuration file /etc/nginx/conf.d/unknown.conf:\nlocation /starwars/ {}\n',
                              '# configuration file /etc/nginx/conf.d/unknown.conf:\nlocation ~ ^/starwars/ {}\n',
                              '# configuration file /etc/nginx/conf.d/unknown.conf:\ninclude /etc/nginx/snippets/swgoh-companion-private.conf;\ninclude /etc/nginx/snippets/swgoh-companion-private.conf;\n'):
                    NAMESPACE['checked'] = lambda *args, **kwargs: (owned + extra).encode()
                    with self.assertRaises(InstallError): NAMESPACE['nginx_preflight'](Path('unused'))
        finally:
            NAMESPACE['checked'] = old

    def test_service_limits_writes_uses_dedicated_user_and_exact_no_connect_flags(self):
        unit = (ROOT / 'deploy/private-service/swgoh-companion.service').read_text()
        for entry in ('User=swgoh-companion', 'Group=swgoh-companion', 'ProtectSystem=strict',
                      'ReadWritePaths=/var/lib/swgoh-companion',
                      'ReadOnlyPaths=/opt/swgoh-companion /var/lib/swgoh-companion/keys',
                      '--no-browser --no-auto-connect --saved-only', 'NoNewPrivileges=yes', 'UMask=0077',
                      'SocketBindDeny=any', 'SocketBindAllow=ipv4:tcp:18865', 'Nice=5', 'CPUWeight=50'):
            self.assertIn(entry, unit)
        self.assertNotIn('PrivateNetwork=yes', unit)
        self.assertEqual(len(re.findall(r'^ReadWritePaths=', unit, re.MULTILINE)), 1)
        self.assertNotIn('MemoryMax=', unit)
        self.assertIn('create_managed_root(DATA, user.pw_gid, user.pw_uid, mode=0o700)', SCRIPT)

    def test_key_generation_is_server_local_atomic_exclusive_and_does_not_print_keys(self):
        program = NAMESPACE['KEY_PROGRAM']
        compile(program, 'server-key-program', 'exec')
        for entry in ('key_size=3072', 'public_exponent=65537', 'secrets.token_bytes(32)', '0o600',
                      'os.link(temporary, path)', 'os.fsync', "retain('migration-private.pem'", "retain('sessions.key'"):
            self.assertIn(entry, program)
        self.assertNotIn('print(', program)
        self.assertNotIn('os.replace(', program)

    def test_transaction_guards_and_nginx_validation_precede_reload(self):
        self.assertIn("'is-active', '--quiet', SERVICE", SCRIPT)
        self.assertIn('Existing companion is active; arrange a safe idle stop first.', SCRIPT)
        self.assertIn('--property=FragmentPath', SCRIPT); self.assertIn('--property=DropInPaths', SCRIPT)
        self.assertIn('Nginx site changed during preparation; no site overwrite.', SCRIPT)
        self.assertLess(SCRIPT.index("checked(['nginx', '-t'])"), SCRIPT.index("checked(['systemctl', 'reload', 'nginx'])"))
        rollback = SCRIPT.split('except BaseException:', 1)[1]
        for entry in ('reversed(previous)', 'atomic_write(path, old, mode, uid, gid)', 'old_current',
                      "'stop', SERVICE", "'daemon-reload'", 'rollback_failed'):
            self.assertIn(entry, rollback)
        self.assertNotIn('shutil.rmtree', SCRIPT)


if __name__ == '__main__':
    unittest.main()
