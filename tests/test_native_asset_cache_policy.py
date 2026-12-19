import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
from native_asset_cache_policy import native_asset_cache_policy as policy

SHA = 'ab235338257dbbb88e118a02e45099f76afc4e14b290076d52bd672640a2854b'
OTHER = '1' * 64
PROOF = dict(verified_static=True, content_sha256=SHA, published_sha256=SHA, client_revalidates=True)


class NativeCachePolicyTests(unittest.TestCase):
    def test_exact_published_hash_name_and_texture_can_be_immutable(self):
        for name in ['character-models/ahsoka-ab235338257dbbb8.glb', 'assets/textures/' + SHA + '.png']:
            p = policy('/starwars/' + name, **PROOF)
            self.assertIn('private, max-age=31536000, immutable', p.cache_control)
            self.assertEqual(p.vary, 'Accept-Encoding')

    def test_mutable_manifest_cycle_and_html_always_revalidate(self):
        for name in ['character-models/manifest.json', 'assets/roster-room-animated-idles/cycles/ahsoka.f32.gz', 'index.html', '']:
            p = policy('/starwars/' + name, immutable_release=True, **PROOF)
            self.assertEqual(p.cache_control, 'private, no-cache, max-age=0, must-revalidate')
            self.assertTrue(p.etag.startswith('W/'))

    def test_published_asset_change_invalidates_revalidation_even_with_same_timestamp(self):
        old = policy('/starwars/character-models/manifest.json', **PROOF)
        new = policy('/starwars/character-models/manifest.json', verified_static=True, content_sha256=OTHER, published_sha256=OTHER, client_revalidates=True)
        self.assertFalse(new.not_modified(old.etag))
        self.assertTrue(new.not_modified(new.etag))

    def test_wrong_hash_filename_is_revalidated_never_immutable(self):
        p = policy('/starwars/character-models/ahsoka-' + '0' * 16 + '.glb', **PROOF)
        self.assertNotIn('immutable', p.cache_control)

    def test_full_published_digest_is_required_not_just_filename(self):
        for proof in [{}, {**PROOF, 'published_sha256': OTHER}, {**PROOF, 'verified_static': False}, {**PROOF, 'content_sha256': 'bad'}]:
            self.assertEqual(policy('/starwars/character-models/ahsoka-ab235338257dbbb8.glb', **proof).cache_control, 'private, no-store')

    def test_all_api_session_history_and_private_paths_remain_no_store(self):
        for name in ['api/status', 'api/game', 'api/browser-settings', 'api/sessions/export', 'session.json', 'history/log.json',
                     'assets/private/anything.glb', 'assets/accounts/x.json', '__companion_entry', 'logs/account.json',
                     'assets/scene-preferences.json', 'assets/browser-settings.json', 'assets/.env']:
            p = policy('/starwars/' + name, **PROOF)
            self.assertEqual(p.cache_control, 'private, no-store');self.assertIsNone(p.etag);self.assertFalse(p.not_modified('*'))

    def test_escaping_or_ambiguous_paths_and_sensitive_queries_are_no_store(self):
        for p in ['https://private.invalid/starwars/assets/a.glb', '/elsewhere/assets/a.glb', '/starwars/assets/../api/status',
                  '/starwars/assets/%2e%2e/api/status', '/starwars/assets/%252e%252e/a.glb', '/starwars//assets/a.glb',
                  '/starwars/assets/a.glb?token=not-retained', '/starwars/assets/a.glb#fragment', '/starwars/assets/a\\b.glb', '/starwars/assets/\x00a.glb']:
            self.assertEqual(policy(p, **PROOF).cache_control, 'private, no-store')

    def test_immutable_release_requires_explicit_never_overwritten_namespace(self):
        name = '/starwars/releases/' + 'a' * 40 + '/assets/cycles/unit.f32.gz'
        self.assertNotIn('immutable', policy(name, **PROOF).cache_control)
        self.assertIn('immutable', policy(name, immutable_release=True, **PROOF).cache_control)
        self.assertNotIn('immutable', policy('/starwars/assets/cycles/unit.f32.gz', immutable_release=True, **PROOF).cache_control)
        self.assertEqual(policy('/starwars/releases/' + 'a' * 40 + '/api/status', immutable_release=True, **PROOF).cache_control, 'private, no-store')

    def test_encoding_has_vary_and_only_actual_encoded_hash_is_a_strong_validator(self):
        weak = policy('/starwars/character-models/manifest.json', content_encoding='br', **PROOF)
        self.assertTrue(weak.etag.startswith('W/'));self.assertEqual(weak.vary, 'Accept-Encoding')
        strong = policy('/starwars/character-models/manifest.json', content_encoding='br', representation_sha256=OTHER, **PROOF)
        self.assertEqual(strong.etag, '"br-sha256-' + OTHER + '"')
        self.assertFalse(policy('/starwars/character-models/manifest.json', content_encoding='gzip', representation_sha256=SHA, **PROOF).not_modified(strong.etag))

    def test_conditional_get_and_head_accept_weak_comparison_without_enabling_writes(self):
        p = policy('/starwars/character-models/manifest.json', **PROOF)
        self.assertTrue(p.not_modified(p.etag.removeprefix('W/'), method='HEAD'))
        self.assertTrue(p.not_modified('"unrelated", ' + p.etag));self.assertTrue(p.not_modified('*'))
        self.assertFalse(p.not_modified(p.etag, method='POST'));self.assertFalse(p.not_modified('x' * 4097))

    def test_unknown_namespace_and_bad_representation_proof_fail_closed(self):
        self.assertEqual(policy('/starwars/secret.txt', **PROOF).cache_control, 'private, no-store')
        for extra in [{'content_encoding': 'invalid'}, {'representation_sha256': 'bad'}]:
            self.assertEqual(policy('/starwars/assets/a.png', **PROOF, **extra).cache_control, 'private, no-store')

    def test_rollback_has_no_validator_and_no_implicit_cache_side_effect(self):
        p = policy('/starwars/character-models/ahsoka-ab235338257dbbb8.glb', enabled=False, **PROOF)
        self.assertEqual(p.headers(), {'Cache-Control': 'private, no-store'});self.assertFalse(p.not_modified('*'))

    def test_mutable_force_cache_clients_keep_no_store_until_injected_transport_is_corrected(self):
        unproved = dict(PROOF, client_revalidates=False)
        p = policy('/starwars/assets/ship-hangar/catalogue.json', **unproved)
        self.assertEqual(p.reason, 'mutable-client-revalidation-unproved');self.assertEqual(p.cache_control, 'private, no-store')
        self.assertIn('immutable', policy('/starwars/character-models/ahsoka-ab235338257dbbb8.glb', **unproved).cache_control)

    def test_explicit_publisher_never_overwritten_namespace_does_not_make_manifest_or_model_alias_immutable(self):
        self.assertIn('immutable', policy('/starwars/assets/roster-room-animated-idles/cycles/ahsoka.f32.gz', immutable_namespace=True, **PROOF).cache_control)
        for path in ['/starwars/character-models/manifest.json','/starwars/character-models/vader.glb','/starwars/assets/runtime/manifest.json']:
            self.assertNotIn('immutable', policy(path, immutable_namespace=True, **PROOF).cache_control)


if __name__ == '__main__':
    unittest.main()
