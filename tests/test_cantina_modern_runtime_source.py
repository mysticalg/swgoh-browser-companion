"""Focused source/support checks. No installation/cache writes or network.
uv run --with UnityPy==1.25.4 python -B -m unittest discover -s tests -p test_cantina_modern_runtime_source.py -v
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class RuntimeSource(unittest.TestCase):
    def test_entire_immutable_base_and_four_historical_reports_preserved(self):
        manifest = load('work/cantina-modern/owned-files.json')
        for f in manifest['files'] + manifest['preservedUntrackedReports']:
            with self.subTest(path=f['path']):
                self.assertEqual(sha(ROOT / f['path']), f['sha256'])

    def test_original_skin_channels_prove_implicit_single_bone_weights(self):
        import UnityPy
        support = load('assets/cantina-modern-runtime/support.json')
        spec = load('assets/cantina-modern/scene-spec.json')
        game = Path('C:/Program Files/EA Games/SWGoH/SWGoH_Data/sharedassets2.assets')
        objects = {o.path_id: o for o in UnityPy.load(str(game)).objects}
        renderers = {r['id']: r for r in spec['renderers']}
        self.assertEqual(len(support['skin']), 9)
        for skin in support['skin']:
            native_id = int(renderers[skin['rendererId']]['mesh'].split(':')[1])
            obj = objects[native_id]
            self.assertEqual(hashlib.sha256(obj.get_raw_data()).hexdigest(), skin['nativeSerializedSha256'])
            channels = obj.read_typetree()['m_VertexData']['m_Channels']
            self.assertEqual(channels[12:14], skin['originalChannels12and13'])
            self.assertEqual(skin['rigidSingleIndex'], channels[12]['dimension'] == 0 and channels[13]['dimension'] == 1)

    def test_native_main_shader_defaults_and_source_program_links(self):
        spec = load('assets/cantina-modern/scene-spec.json')
        evidence = load('work/cantina-modern-runtime/shader-evidence.json')
        for record in evidence:
            shader = next(s for s in spec['shaders'] if s['id'] == record['source'])
            self.assertEqual(record['nativeSerializedSha256'], shader['sha256'])
            props = {p['m_Name']: p for p in shader['parsedForm']['m_PropInfo']['m_Props']}
            self.assertEqual(props['_MaskTex']['m_DefTexture']['m_DefaultName'], 'black')
            self.assertEqual(props['_MainTex']['m_DefTexture']['m_DefaultName'], 'white')
            program = shader['parsedForm']['m_SubShaders'][0]['m_Passes'][0]['progFragment']
            # Unity 6 uses player-program arrays; the old subprogram array is empty.
            self.assertEqual(program['m_SubPrograms'], [])
            native = next(p for group in program['m_PlayerSubPrograms'] for p in group if p['m_BlobIndex'] == 20)
            keywords = shader['parsedForm']['m_KeywordNames']
            self.assertIn('LIGHTMAP_ON', [keywords[k] for k in native['m_KeywordIndices']])
            self.assertIn(20, [p['entryIndex'] for p in record['programs']])

    def test_body_only_measurements_and_output_guard(self):
        support = load('assets/cantina-modern-runtime/support.json')
        expected = {'753': 1.8748843605988648, '1680': 1.8805195777680677,
                    '1456': 1.335044836777612, '624': 1.844842015988509, '880': 1.3708454699707784}
        self.assertEqual(len(support['bodyMeasurements']), 5)
        for b in support['bodyMeasurements']:
            self.assertAlmostEqual(b['heightNative'], expected[b['actorNodeId']], places=6)
            self.assertIn('main-body vertices', b['method'])
        module_spec = importlib.util.spec_from_file_location('modern_runtime_support', ROOT / 'tools/cantina_modern_runtime_support.py')
        module = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(module)
        with self.assertRaises(ValueError):
            module.write(ROOT / 'assets/cantina-modern/scene-spec.json', b'must not write')


if __name__ == '__main__':
    unittest.main()
