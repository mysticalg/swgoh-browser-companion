"""Evidence assertions for the original Modern room. No game/network calls.

uv run --with pillow python -B -m unittest discover -s tests -p test_cantina_modern_native.py -v
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import unittest

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / 'assets/cantina-modern'


def load(name):
    return json.loads((ASSETS / name).read_text(encoding='utf-8'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class NativeModernEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scene = load('scene-spec.json')
        cls.proof = load('source-proof.json')
        cls.nodes = {n['id']: n for n in cls.scene['nodes']}
        cls.animation = {a['id']: a for a in load('native-animation.json')}

    def test_distinct_installed_scene_and_catalogue_identity(self):
        s = self.scene
        self.assertEqual(s['nativeRootName'], 'env_home_pre')
        self.assertEqual(s['nativeRoot'], '18')
        self.assertEqual(s['coordinateContract']['nativeRootScale'], [1, 1, 1])
        self.assertEqual(self.proof['buildSettings']['scenes'][2], s['nativeScene'])
        self.assertEqual(s['nativeScene'], 'Assets/Scenes/scene.home_scene.unity')
        self.assertEqual(s['preferredDefaultVariant'], 'modern')
        self.assertTrue(self.proof['classicComparison']['modernIsDistinctInstalledScene'])
        self.assertEqual(self.proof['classicComparison']['cacheRoot'], 'env.env_home_screen_cantina_01_pre')
        sources = {Path(f['path']).name: f for f in self.proof['sourceFiles']}
        self.assertEqual(sources['level2']['sha256'], '593a38839dc94023ce60c446a4d54ad8696169f38ab1defcbb29373a9d5cb58d')
        self.assertEqual(self.nodes['244']['name'], 'home_holotable_campaign')
        self.assertEqual(self.nodes['1606']['name'], 'home_holotable_events')
        self.assertEqual(self.nodes['1447']['name'], 'Prop Era')
        self.assertEqual(self.proof['catalogueSelections']['rotation_camera_rig']['cacheRevision'], 'b846b5fbd01300000000000000000000')

    def test_installed_and_cache_inputs_unchanged_since_export(self):
        # Live read-only evidence, not just a checksum comparison within the package.
        for f in self.proof['sourceFiles'] + [self.proof['catalogue']]:
            with self.subTest(path=f['path']):
                self.assertEqual(sha(Path(f['path'])), f['sha256'])
        self.assertEqual(sha(ROOT / 'work/cantina-modern/reference.png'), self.proof['referenceSha256'])

    def test_complete_renderer_graph_and_static_batch_coordinates(self):
        s = self.scene
        self.assertEqual(len(s['nodes']), 1723)
        self.assertEqual(len(s['renderers']), 462)
        self.assertEqual(s['skippedRenderers'], [])
        meshes = {m['id']: m for m in s['meshes']}
        materials = {m['id'] for m in s['materials']}
        for r in s['renderers']:
            with self.subTest(renderer=r['id']):
                self.assertIn(r['nodeId'], self.nodes)
                self.assertIn(r['mesh'], meshes)
                m = meshes[r['mesh']]
                self.assertLessEqual(r['groups']['first'] + r['groups']['count'], len(m['groups']))
                for mid, ptr in zip(r['materials'], r['native']['m_Materials']):
                    if mid is None:
                        self.assertEqual(ptr['m_PathID'], '0')
                    else:
                        self.assertIn(mid, materials)
                if r['staticBatched'] and r['native']['m_StaticBatchRoot']['m_PathID'] == '0':
                    self.assertEqual(r['geometryWorldMatrix'], [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1])
        # An Events card really uses the installed built-in Quad, not a fabricated plane.
        card = next(r for r in s['renderers'] if r['nodeId'] == '1468')
        self.assertEqual(card['mesh'], 'unity default resources:10210')

    def test_geometry_buffers_and_native_texture_dimensions(self):
        from PIL import Image
        for m in self.scene['meshes']:
            raw = (ASSETS / m['path']).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), m['sha256'])
            for a in m['attributes'].values():
                width = 2 if a['type'] == '<u2' else 4
                self.assertEqual(a['offset'] % width, 0)
                self.assertEqual(a['bytes'], a['count'] * a['itemSize'] * width)
                self.assertLessEqual(a['offset'] + a['bytes'], len(raw))
            a = m['attributes']['index']
            indices = struct.unpack_from('<' + 'I' * a['count'], raw, a['offset'])
            self.assertLess(max(indices), m['vertexCount'])
        for t in self.scene['textures']:
            with Image.open(ASSETS / t['path']) as image:
                self.assertEqual(list(image.size), t['size'])
                self.assertEqual(hashlib.sha256(image.convert('RGBA').tobytes()).hexdigest(), t['rgbaSha256'])
        self.assertEqual(len(self.scene['lightmaps']), 1)
        lm = next(t for t in self.scene['textures'] if t['id'] == self.scene['lightmaps'][0])
        self.assertEqual(lm['name'], 'Lightmap-0_comp_light')
        self.assertEqual(lm['size'], [1024, 1024])

    def test_authored_state_scale_and_native_routing_evidence(self):
        layout = next(c['data'] for c in self.nodes['18']['components'] if c['script'] == 'HomeBaseCantinaLayout')
        self.assertEqual(len(layout['_cantinaProps']), 12)
        self.assertEqual(layout['_dynamicPatronRoot']['m_PathID'], '1411')
        self.assertEqual(layout['_cantinaActors'], [])
        self.assertFalse(self.nodes['914']['activeSelf'])  # locked Events mesh
        self.assertTrue(self.nodes['349']['activeSelf'])   # unlocked Events mesh
        bodies = {b['nodeId']: b for b in self.scene['bodyReferences']}
        self.assertAlmostEqual(bodies['1680']['worldScale'][1], 1.0)
        self.assertAlmostEqual(bodies['753']['worldScale'][1], 1.0)
        self.assertAlmostEqual(bodies['1456']['worldScale'][1], .7)
        markers = {m['nodeId']: m for m in self.scene['markers']}
        board = markers['244']['boundsNative']
        self.assertAlmostEqual(board['min'][0], -3.99451804, places=6)
        self.assertAlmostEqual(board['max'][2], 3.25510287, places=6)
        door = markers['1423']['boundsNative']
        self.assertAlmostEqual(door['min'][2], 11.26499345, places=6)
        # Its descendants bound a thin native icon quad, not the physical Era table.
        era_icon = markers['1447']['boundsNative']
        self.assertLess(era_icon['max'][0] - era_icon['min'][0], 1e-6)
        self.assertGreater(markers['167']['boundsNative']['max'][0] - markers['167']['boundsNative']['min'][0], 1.8)

    def test_native_camera_and_actual_legacy_curve_timing(self):
        rig = self.scene['cameraRig']
        arc = next(c['data'] for c in rig if c.get('script') == 'EnvironmentArcCameraController')
        self.assertAlmostEqual(arc['_autoRotateTime'], 1.8, places=6)
        self.assertEqual((arc['_minYaw'], arc['_maxYaw']), (-35, 35))
        self.assertFalse(self.scene['cameraSource']['runtimeSelectionVerified'])
        door = self.animation['sharedassets2.assets:423']['native']
        keys = door['m_PositionCurves'][0]['curve']['m_Curve']
        # Muscle metadata stopTime=1 is not the duration of these legacy curves.
        self.assertAlmostEqual(keys[-1]['time'], 85.4, places=4)
        self.assertAlmostEqual(keys[2]['time'], 10.333333, places=5)
        self.assertAlmostEqual(keys[2]['value']['y'], 2.5)
        self.assertEqual(door['m_WrapMode'], 2)
        self.assertEqual(door['m_Events'][0]['data'], 'Play_AMB_SW_cantina_door_open_01')
        unlock = self.animation['sharedassets2.assets:422']['native']
        self.assertAlmostEqual(unlock['m_PositionCurves'][0]['curve']['m_Curve'][-1]['time'], 2.01666665, places=6)
        self.assertEqual(unlock['m_FloatCurves'][0]['attribute'], 'm_IsActive')
        controller = self.animation['sharedassets2.assets:443']['native']
        self.assertEqual({p['m_PathID'] for p in controller['m_AnimationClips']}, {'425', '426', '427'})
        self.assertEqual(sum(a['type'] == 'Avatar' for a in self.animation.values()), 5)

    def test_inventory_and_all_original_effect_payloads(self):
        inventory = load('inventory.json')
        listed = {f['path'] for f in inventory['files']}
        actual = {p.relative_to(ROOT).as_posix() for p in ASSETS.rglob('*') if p.is_file() and p.name != 'inventory.json'}
        self.assertEqual(listed, actual)
        for f in inventory['files']:
            p = (ROOT / f['path']).resolve()
            self.assertTrue(p.is_relative_to(ASSETS.resolve()))
            self.assertEqual(p.stat().st_size, f['bytes'])
            self.assertEqual(sha(p), f['sha256'])
        effects = load('native-effects.json')
        self.assertEqual(sum(e['type'] == 'ParticleSystem' for e in effects), 289)
        self.assertEqual(sum(e['type'] == 'ParticleSystemRenderer' for e in effects), 289)
        for a in list(self.animation.values()) + effects:
            self.assertEqual(sha(ASSETS / a['originalSerializedPath']), a['sha256'])

    def test_exporter_output_guard_and_bad_catalogue_data(self):
        spec = importlib.util.spec_from_file_location('modern_export', ROOT / 'tools/extract_modern_cantina_assets.py')
        exporter = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(exporter)
        with self.assertRaises(ValueError):
            exporter.write(ROOT / 'main.js', b'must never write')
        with self.assertRaises(ValueError):
            exporter.wire(b'\x0a\x05x')
        self.assertEqual(exporter.cache_version(5239495681738225741), '906db6484d3833000000000000000000')


if __name__ == '__main__':
    unittest.main()
