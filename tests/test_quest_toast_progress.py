import hashlib
import json
from pathlib import Path
import runpy
import unittest

ROOT=Path(__file__).resolve().parents[1]

class ProgressSpriteTests(unittest.TestCase):
    def test_original_missing_package_sprite_matches_both_pinned_atlas_revisions(self):
        png,metadata=runpy.run_path(str(ROOT/'tools/extract_quest_toast_progress.py'))['extract']()
        package=ROOT/'assets/quest-toast-native/progress'
        self.assertEqual((package/'progress_bar_progress.png').read_bytes(),png)
        self.assertEqual(json.loads((package/'manifest.json').read_text()),metadata)
        self.assertEqual(hashlib.sha256(png).hexdigest(),metadata['sha256'])
        self.assertEqual(metadata['size'],[22,22])
        self.assertEqual(metadata['bordersLTRB'],[10,10,10,10])
        self.assertEqual(len(metadata['widgets']),3)
        self.assertTrue(all(w['data']['m_Enabled']==0 and w['data']['mDepth']==5 for w in metadata['widgets']))

if __name__=='__main__':unittest.main()
