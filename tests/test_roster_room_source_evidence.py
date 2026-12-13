"""Fresh read-only native geometry/skin comparisons, not handpicked heights."""
import sys,json,unittest,gc,os,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/'tools'))
REPLAY=os.environ.get('SWGOH_REPLAY_ROSTER_NATIVE_SOURCE')=='1'
if REPLAY:
    import export_roster_room_source_evidence as e
    import roster_room_source_evidence_catalogue as c
    import numpy as np

@unittest.skipUnless(REPLAY, 'Original-cache/native-VM source replay is opt-in; producer already verified the immutable package')
class SourceEvidence(unittest.TestCase):
    def test_native_representatives_and_original_skin(self):
        catalogue=json.loads((e.OUT/'catalogue.json').read_text());models=catalogue['models']
        # Resolve by source key fragments because display labels are not identity.
        keys=['vader','yodagrandmaster','r2','b1','zeb','malak']
        for fragment in keys:
            key=fragment if fragment in models else next(k for k in models if fragment in k)
            with self.subTest(key=key):
                actual=e.verify_one(key,ROOT/'assets/cantina/avatars'/f'{key}.glb');stored=models[key]
                self.assertEqual(actual['modelSha256'],stored['modelSha256'])
                self.assertEqual(actual['sourceBundleSha256'],stored['sourceBundleSha256'])
                self.assertEqual(actual['animators'],stored['animators'])
                self.assertEqual(actual['renderers'],stored['renderers'])
                for name in ['modelToNativeMatrix','nativeRootWorldMatrix','exportNormalizationMatrix']:
                    np.testing.assert_array_equal(actual[name],stored[name])
                _,anatomy=c.probes(key,actual)
                self.assertEqual(anatomy,stored['anatomy'])
                self.assertLess(actual['proof']['referenceBoneMaxError'],1e-10)
                self.assertLess(actual['proof']['inverseBindMaxError'],2e-5)
                self.assertLess(actual['proof']['nativeReconstructionMaxError'],2e-6)
            gc.collect()
        # Heights are measured above against originals, rather than assigned.
        self.assertGreater(models['vader']['anatomy']['height'],models['yodagrandmaster']['anatomy']['height']*1.8)
        self.assertNotEqual(models['vader']['exporterNormalizationScale'],models['yodagrandmaster']['exporterNormalizationScale'])
    def test_pinned_export_recipe_and_primary_members(self):
        inventory=json.loads((e.OUT/'source/primary-inventory.json').read_text())
        for name,sha in inventory['files'].items():self.assertEqual(e.sha((c.P/name).read_bytes()),sha)
        self.assertEqual(e.sha((ROOT/'tools/extract_cantina_assets.py').read_bytes()),inventory['files']['tools/extract_cantina_assets.py'])
    def test_source_pose_replay_humanoid_and_direct(self):
        import roster_room_source_evidence_pose as p
        from export_cantina_mandalorian_locomotion import AnimatorCPU
        cpu=AnimatorCPU();names=json.loads((e.WORK/'binding-names.json').read_text())
        for key in ['han','bb8']:
            with self.subTest(key=key):
                actual=p.one(key,names,cpu)
                stored=json.loads((e.OUT/'poses'/f'{key}.json').read_text())
                for field in ['avatarTreeSha256','controllerTreeSha256','clipTreeSha256','sourceZero','nativeEvaluation','originalSkinInputs']:
                    self.assertEqual(actual[field],stored[field])
                self.assertTrue(actual['ownAnimatorVerified'])
                self.assertTrue(actual['nativeEvaluation']['completeDirectBindings'])
                self.assertEqual(len(actual['sourceZero']['muscles']),95)
                for skin in actual['originalSkinInputs']:
                    if skin['sourcePositionRecoveryMaxError'] is not None:self.assertLess(skin['sourcePositionRecoveryMaxError'],1e-5)

class PortableSourceMetadata(unittest.TestCase):
    def test_catalogue_fingerprint_and_all_exact_current_model_bindings(self):
        raw=(ROOT/'assets/roster-room-source-evidence/catalogue.json').read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),'c7f9ea4ed5ed319060a8465d3cfd3eb75f8dea3f84382470d545c448a99e87d0')
        rows=json.loads(raw)['models'];manifest=json.loads((ROOT/'dist/character-models/manifest.json').read_bytes())['models']
        self.assertEqual(len(rows),351)
        for key,row in rows.items():
            self.assertEqual(row['modelSha256'],manifest[key]['sha256'])
            self.assertEqual(row['primaryPoseSha256'],manifest[key]['animation']['sha256'])

    def test_all_pose_receipts_have_their_pinned_hash_and_matching_model(self):
        rows=json.loads((ROOT/'assets/roster-room-source-evidence/catalogue.json').read_bytes())['models']
        for key,row in rows.items():
            evidence=row['poseEvidence'];raw=(ROOT/'assets/roster-room-source-evidence'/evidence['file']).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),evidence['sha256'])
            pose=json.loads(raw);self.assertEqual(pose['modelSha256'],row['modelSha256'])
            self.assertEqual(pose['poseSha256'],row['primaryPoseSha256'])

if __name__=='__main__':unittest.main()
