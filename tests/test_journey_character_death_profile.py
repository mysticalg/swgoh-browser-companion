import dataclasses
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import journey_character_death_profile as profiles


class CharacterDeathProfileTests(unittest.TestCase):
    def test_all_captured_revisions_keep_exact_float32_named_values(self):
        rows = [
            ('char_zamwesell_pre', '014cc80696e066d4bbc6ab8c82ce21fb5f9eea93992f56fe2ab334a9ebdc274e'),
            ('char_zamwesell_pre', 'bfe613f25323c2b6f8577678b206b45133604188d009f6533d8ad3b2a0876942'),
            ('char_wampa_pre', 'bb9a0b69f7ceb05c78f7c9ad28baa6ee643efec5fb5f2ef9128436de0994f955'),
            ('char_wampa_pre', 'faa7d364a7309af70ce09a198eb3b58a7c6d280b571980c555fcc4f33dd58db2'),
        ]
        for prefab, digest in rows:
            with self.subTest(prefab=prefab, digest=digest):
                p = profiles.profile_for(prefab, digest)
                self.assertEqual(struct.pack('<f', p.wait_duration).hex(), '9a99193e')
                self.assertEqual(struct.pack('<f', p.fade_duration).hex(), '3333333f')
                self.assertTrue(p.play_sequence)
                self.assertFalse(p.real_time)
                self.assertFalse(p.suppress_death_sequence)

    def test_prefab_and_revision_identity_cannot_be_substituted(self):
        digest = '014cc80696e066d4bbc6ab8c82ce21fb5f9eea93992f56fe2ab334a9ebdc274e'
        for prefab, source in [('ZAMWESELL', digest), ('Zam Wesell', digest),
                               ('char_wampa_pre', digest), ('char_zamwesell_pre', '0' * 64),
                               ('char_zamwesell_pre', None), ('char_zamwesell_pre', 'captured')]:
            with self.subTest(prefab=prefab, source=source), self.assertRaises(profiles.UnsupportedCharacterDeathProfile):
                profiles.profile_for(prefab, source)

    def test_profile_contains_compact_original_object_evidence(self):
        digest = 'faa7d364a7309af70ce09a198eb3b58a7c6d280b571980c555fcc4f33dd58db2'
        p = profiles.profile_for('char_wampa_pre', digest.upper())
        e = p.evidence()
        self.assertEqual(e['sourceSha256'], digest)
        self.assertEqual(e['fsmPathId'], -4549486823360340838)
        self.assertEqual(e['componentPathId'], 4952334341341451202)
        self.assertFalse(e['runtimeRendererJobsVerified'])
        self.assertFalse(e['completeBattleVerified'])
        self.assertNotIn('path', e)

    def test_returned_profile_is_immutable(self):
        p = profiles.profile_for('char_zamwesell_pre',
            '014cc80696e066d4bbc6ab8c82ce21fb5f9eea93992f56fe2ab334a9ebdc274e')
        with self.assertRaises(dataclasses.FrozenInstanceError):
            p.wait_duration = 0


if __name__ == '__main__':
    unittest.main()
