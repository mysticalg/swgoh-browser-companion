import importlib.util
from pathlib import Path
import tempfile
import unittest

spec=importlib.util.spec_from_file_location('static_patch',Path(__file__).resolve().parents[1]/'tools/prepare_private_static_cache_patch.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)

class StaticCachePatchTests(unittest.TestCase):
    def test_expected_open_snippet_matches_original_installer_function(self):
        source=(Path(__file__).resolve().parents[1]/'deploy/private-service/install.sh').read_text()
        function=source[source.index('def nginx_snippet('):source.index('\ndef patched_site(')]
        scope={'MARKER':b'Managed by swgoh-private-service installer v1\n'}
        exec(compile(function,'original-nginx-snippet','exec'),scope)
        self.assertEqual(scope['nginx_snippet']('open'),p.EXPECTED)

    def test_only_one_existing_header_changes_without_location_inheritance(self):
        new,extra=p.transform(p.EXPECTED,p.sha(p.EXPECTED))
        self.assertEqual(new.replace(('add_header Cache-Control '+p.VARIABLE+' always;').encode(),b'add_header Cache-Control "private, no-store" always;'),p.EXPECTED)
        first,second=new.split(b'location ^~ /starwars/ {\n')
        self.assertIn(b'add_header Cache-Control "private, no-store" always;',first)
        self.assertIn(b'add_header X-Robots-Tag',second)
        for body in (first,second):
            self.assertIn(b'proxy_hide_header Cache-Control;',body)
            self.assertIn(b'proxy_no_cache 1;',body)
            self.assertIn(b'proxy_cache_bypass 1;',body)
            self.assertIn(b'auth_basic off;',body)
        self.assertEqual(extra.count(b'map '),1)
        self.assertNotIn(b'proxy_cache ',extra)

    def test_absent_duplicate_ambiguous_modified_locations_fail_closed(self):
        cases=[b'',p.EXPECTED+p.EXPECTED,p.EXPECTED.replace(b'location ^~ /starwars/',b'location /starwars/'),p.EXPECTED.replace(b'auth_basic off;',b'auth_basic "Login";'),p.EXPECTED+b'location /simcity/ { return 200; }\n',p.EXPECTED.replace(b'    proxy_no_cache 1;\n',b''),p.EXPECTED.replace(b'\n',b'\r\n')]
        for raw in cases:
            with self.subTest(raw=raw[:30]),self.assertRaises(p.PatchError):p.transform(raw,p.sha(raw))
        with self.assertRaises(p.PatchError):p.transform(p.EXPECTED,'0'*64)

    def test_only_successful_static_get_head_without_queries_is_immutable(self):
        for method in ('GET','HEAD'):
            for status in (200,206,304):
                self.assertEqual(p.policy_probe(method,status,'/starwars/assets/roster/a.glb'),p.IMMUTABLE)
        for path in ('/starwars','/starwars/','/starwars/index.html','/starwars/api/status','/starwars/api/history','/starwars/sessions/a','/starwars/character-models/a.glb','/starwars/local-native/a','/simcity/assets/a','/starwars/assets/','/api/status'):
            self.assertEqual(p.policy_probe('GET',200,path),p.NO_STORE)
        for method in ('POST','PUT','DELETE','OPTIONS'):
            self.assertEqual(p.policy_probe(method,200,'/starwars/assets/a.glb'),p.NO_STORE)
        for status in (201,301,302,400,401,403,404,500):
            self.assertEqual(p.policy_probe('GET',status,'/starwars/assets/a.glb'),p.NO_STORE)
        self.assertEqual(p.policy_probe('GET',200,'/starwars/assets/a.glb',True),p.NO_STORE)
        # Nginx normalizes /assets/../api before the map sees $uri.
        self.assertEqual(p.policy_probe('GET',200,'/starwars/api/status'),p.NO_STORE)

    def test_rollback_restores_exact_config_bytes_and_rejects_drift(self):
        new,_=p.transform(p.EXPECTED,p.sha(p.EXPECTED))
        self.assertEqual(p.rollback(new,p.EXPECTED,p.sha(new),p.sha(p.EXPECTED)),p.EXPECTED)
        with self.assertRaises(p.PatchError):p.rollback(new+b'# drift',p.EXPECTED,p.sha(new),p.sha(p.EXPECTED))

    def test_prepare_only_new_workspace_artifacts_never_changes_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'copied.conf';source.write_bytes(p.EXPECTED)
            r=p.prepare(source,root/'out',p.sha(p.EXPECTED))
            self.assertFalse(r['applied']);self.assertFalse(r['reloaded']);self.assertEqual(source.read_bytes(),p.EXPECTED)
            self.assertEqual((root/'out/snippet-before.conf').read_bytes(),p.EXPECTED)
            p.prepare(source,root/'out',p.sha(p.EXPECTED))
            (root/'out/snippet-after.conf').write_bytes(b'other')
            with self.assertRaises(p.PatchError):p.prepare(source,root/'out',p.sha(p.EXPECTED))

if __name__=='__main__':unittest.main()
