"""Offline package/input assertions; no cache/DLL/game access required."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('native_axes_export',ROOT/'tools/export_cantina_rig_native_axes.py')
tool=importlib.util.module_from_spec(spec);spec.loader.exec_module(tool)
OUT=ROOT/'assets/cantina/rig-native-axes'

class NativeAxesTests(unittest.TestCase):
    def test_exact_bounded_identity_manifest(self):
        manifest=json.loads((OUT/'manifest.json').read_text())
        self.assertEqual(set(manifest['rigs']),set(tool.MODELS))
        for key,row in manifest['rigs'].items():
            definition,model,sha=tool.MODELS[key]
            self.assertEqual((row['definition'],row['modelFile'],row['modelSha256']),(definition,model,sha))
            self.assertEqual(tool.digest(ROOT/model),sha)
            avatar=json.loads((OUT/'source'/key/'avatar.json').read_text())
            self.assertEqual(tool.tree_digest(avatar),tool.AVATARS[key])
            self.assertEqual(row['avatarSha256'],tool.AVATARS[key])

    def test_generic_avatars_fail_closed_without_calling_native_math(self):
        for key in ['han','jediconsular']:
            avatar=json.loads((OUT/'source'/key/'avatar.json').read_text())
            self.assertFalse(tool.supported_human(avatar['m_Avatar']['m_Human']['data']))
            row=json.loads((OUT/'manifest.json').read_text())['rigs'][key]
            for kind in ['walk','lookleft','shoulder']:
                self.assertFalse(row['clips'][kind]['enabled'])
                self.assertNotIn('file',row['clips'][kind])
                self.assertIn('Generic',row['clips'][kind]['blocker'])

    def test_human_target_axes_are_complete_and_not_an_arbitrary_source_avatar(self):
        for key in ['vader','luke_ep4']:
            h=json.loads((OUT/'source'/key/'avatar.json').read_text())['m_Avatar']['m_Human']['data']
            self.assertTrue(tool.supported_human(h))
            self.assertGreaterEqual(len(h['m_Skeleton']['data']['m_AxesArray']),21)
            malformed=copy.deepcopy(h);malformed['m_HumanBoneIndex'][0]=999999
            self.assertFalse(tool.supported_human(malformed))
            malformed['m_HumanBoneIndex'][0]=-1;self.assertFalse(tool.supported_human(malformed))

    def test_original_source_curves_and_native_duration_are_preserved(self):
        m=json.loads((OUT/'manifest.json').read_text())
        for key,r in m['rigs'].items():
            for kind,c in r['clips'].items():
                source=json.loads((OUT/'source'/key/(kind+'-clip.json')).read_text())
                self.assertEqual(tool.tree_digest(source),c['originalClipTreeSha256'])
                if 'file' not in c:continue
                data=json.loads((OUT/c['file']).read_text())
                self.assertEqual(data['duration'],source['m_MuscleClip']['m_StopTime']-source['m_MuscleClip']['m_StartTime'])
                self.assertEqual(hashlib.sha256((OUT/c['file']).read_bytes()).hexdigest(),c['sha256'])
                self.assertEqual(c['measurement']['groundCorrection'],0)

    def test_disabled_source_gaps_are_explicit_not_hidden_by_a_floor_shift(self):
        m=json.loads((OUT/'manifest.json').read_text())
        self.assertLess(m['rigs']['vader']['clips']['walk']['measurement']['soleRange'][0],-.04)
        self.assertFalse(m['rigs']['vader']['clips']['walk']['enabled'])
        self.assertTrue(m['rigs']['vader']['clips']['lookleft']['enabled'])
        self.assertTrue(m['rigs']['han']['clips']['idle']['enabled'])
        for c in m['rigs']['luke_ep4']['clips'].values():self.assertFalse(c['enabled'])

    def test_reused_inputs_cannot_swap_models_or_target_avatars(self):
        m=json.loads((OUT/'manifest.json').read_text());inputs=dict(version=1,rigs={})
        for key,r in m['rigs'].items():
            avatar=json.loads((OUT/'source'/key/'avatar.json').read_text());clips={}
            for kind,c in r['clips'].items():
                clips[kind]=dict(clip=json.loads((OUT/'source'/key/(kind+'-clip.json')).read_text()),treeSha256=c['originalClipTreeSha256'])
            inputs['rigs'][key]=dict(definition=r['definition'],model=r['modelFile'],modelSha256=r['modelSha256'],avatar=avatar,avatarSha256=r['avatarSha256'],clips=clips)
        tool.validate_inputs(inputs)
        bad=copy.deepcopy(inputs);bad['rigs']['vader']['model']='../other.glb'
        with self.assertRaisesRegex(ValueError,'identity mismatch'):tool.validate_inputs(bad)
        bad=copy.deepcopy(inputs);bad['rigs']['vader']['avatar']=bad['rigs']['han']['avatar']
        with self.assertRaisesRegex(ValueError,'Avatar mismatch'):tool.validate_inputs(bad)

if __name__=='__main__':unittest.main()
