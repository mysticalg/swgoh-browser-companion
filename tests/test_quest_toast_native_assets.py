"""Focused local extraction checks; no game calls, no writes to original inputs."""
import hashlib
import io
import json
from pathlib import Path
import runpy
import struct
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = runpy.run_path(str(ROOT/'tools/extract_quest_toast_native_assets.py'))
PACKAGE = ROOT/'assets/quest-toast-native'


class NativeToastPackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((PACKAGE/'manifest.json').read_text())

    def test_output_hashes_and_safe_paths(self):
        for row in self.manifest['outputs']:
            path = (PACKAGE/row['path']).resolve()
            self.assertTrue(path.is_relative_to(PACKAGE))
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), row['sha256'])
        with self.assertRaises(ValueError):
            TOOL['safe_write'](ROOT/'forbidden-write-test.bin', b'no')

    def test_sources_and_crop_pixels_match_original_atlas_rectangles(self):
        import UnityPy
        from PIL import Image
        sources = {s['id']: s for s in self.manifest['sources']}; decoded = {}
        self.assertEqual(len(sources), 9)
        for source in sources.values():
            self.assertEqual(hashlib.sha256(Path(source['path']).read_bytes()).hexdigest(), source['sha256'])
        for sprite in self.manifest['sprites']:
            self.assertEqual(sprite['variants'][0]['cropRgbaSha256'], sprite['variants'][1]['cropRgbaSha256'])
            for variant in sprite['variants']:
                source = sources[variant['texture']['source']]; pid = int(variant['texture']['pathId'])
                key = (source['id'], pid)
                if key not in decoded:
                    env = UnityPy.load(source['path'])
                    decoded[key] = next(o for o in env.objects if o.path_id == pid).read().image.convert('RGBA')
                atlas = decoded[key]; x,y,w,h = variant['rect']
                original = atlas.crop((x,y,x+w,y+h))
                with Image.open(PACKAGE/sprite['path']) as actual:
                    self.assertEqual(actual.size, (w,h))
                    self.assertEqual(actual.convert('RGBA').tobytes(), original.tobytes())
                self.assertLessEqual(sum(sprite['bordersLTRB'][:2]), w)
                self.assertLessEqual(sum(sprite['bordersLTRB'][2:]), h)
                self.assertEqual(sprite['uvUnityBottomLeft'], [x/atlas.width,1-(y+h)/atlas.height,(x+w)/atlas.width,1-y/atlas.height])

    def test_original_font_bytes_are_usable_and_have_native_metrics(self):
        import UnityPy
        from fontTools.ttLib import TTFont
        source = next(s for s in self.manifest['sources'] if s['id'].startswith('shared_resourcecontainer/'))
        native = {o.path_id:o for o in UnityPy.load(source['path']).objects}
        for row in self.manifest['fonts']:
            raw = (PACKAGE/row['path']).read_bytes(); font = TTFont(io.BytesIO(raw))
            self.assertEqual(raw,bytes(native[int(row['source']['pathId'])].read_typetree()['m_FontData']))
            self.assertEqual(hashlib.sha256(raw).hexdigest(), row['originalBytesSha256'])
            self.assertEqual(font['head'].unitsPerEm, row['openTypeMetrics']['unitsPerEm'])
            self.assertTrue(all(ord(c) in font.getBestCmap() for c in 'Quest complete 10/10'))
            self.assertGreater(len(row['glyphAdvances']), 250)

    def test_stream_keys_preserve_source_coefficients_and_layout(self):
        import UnityPy
        animations = json.loads((PACKAGE/'animation-curves.json').read_text())
        source = next(s for s in self.manifest['sources'] if s['id']==animations['source'])
        native = {o.path_id:o for o in UnityPy.load(source['path']).objects}
        self.assertEqual(len(animations['clips']), 13)
        self.assertEqual(len(animations['timelines']), 14)
        key_count = 0
        for clip in animations['clips']:
            original = native[int(clip['pathId'])].read_typetree()['m_MuscleClip']['m_Clip']['data']
            self.assertEqual(clip['streamed']['words'], original['m_StreamedClip']['data'])
            self.assertEqual(clip['constants'], original['m_ConstantClip']['data'])
            self.assertEqual(clip['dense'], original['m_DenseClip'])
            self.assertEqual(clip['unresolvedPropertyHashes'], [])
            frames = TOOL['streamed_frames'](clip['streamed']['words'])
            self.assertEqual(TOOL['clean'](frames), clip['streamed']['frames'])
            for channel in clip['channels']:
                self.assertIsNotNone(channel['property'])
                if channel['storage'] == 'streamed':
                    for key in channel['keys']:
                        self.assertEqual(key['value'], key['coefficients'][3])
                        key_count += 1
        self.assertEqual(key_count, 81)
        # An independent synthetic record verifies binary ordering and polynomial coefficients.
        raw = struct.pack('<fii4f', .25, 1, 2, 3, 4, 5, 6)
        frame = TOOL['streamed_frames'](struct.unpack('<7I', raw))[0]
        self.assertEqual(frame, {'time':.25,'keys':[{'index':2,'coefficients':[3,4,5,6],'value':6}]})
        with self.assertRaises(ValueError): TOOL['streamed_frames']([0])

    def test_sound_event_association_and_honest_media_gap(self):
        audio = json.loads((PACKAGE/'sound-cues.json').read_text())
        self.assertEqual(len(audio['events']), 5)
        self.assertEqual(len(audio['sources']), 5)
        for event in audio['events']:
            self.assertTrue(event['name'].startswith('Play_UI_toaster_'))
            self.assertEqual(event['id'], TOOL['wwise_hash'](event['name']))
            self.assertGreater(len(event['uses']), 0)
            self.assertEqual(event['matches'], [])
            self.assertEqual(event['status'], 'not-in-inspected-installed-banks')
        self.assertEqual(audio['decodedAudio'], [])
        self.assertFalse(list(PACKAGE.rglob('*.wav')))

    def test_nine_slice_render_preserves_corner_pixels_and_handles_zero_center(self):
        from PIL import Image
        image = Image.open(PACKAGE/'sprites/toast_bg_standard.png').convert('RGBA')
        stretched = TOOL['nine_slice'](image,(410,154),[78,78,64,70])
        self.assertEqual(image.crop((0,0,78,64)).tobytes(),stretched.crop((0,0,78,64)).tobytes())
        fill=Image.open(PACKAGE/'sprites/progress_bar_fill.png').convert('RGBA')
        self.assertEqual(TOOL['nine_slice'](fill,(346,8),[2,2,4,4]).size,(346,8))
        with Image.open(PACKAGE/'montage.png') as montage:
            montage.load(); self.assertEqual(montage.size,(980,900))


if __name__ == '__main__': unittest.main()
