"""Offline validation of the original rewards package, no app/helper import."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('rewards_extractor',ROOT/'tools/extract_smart_run_native_rewards.py')
extractor=importlib.util.module_from_spec(spec);spec.loader.exec_module(extractor)
PACKAGE=ROOT/'assets/smart-run-native-rewards'
load=lambda name:json.loads((PACKAGE/name).read_bytes())
sha=lambda raw:hashlib.sha256(raw).hexdigest()


class NativeRewardPackageTests(unittest.TestCase):
    def test_original_cache_pins(self):
        for row in load('source-pins.json')['sources']:
            raw=(extractor.CACHE/row['relativePath']).read_bytes()
            self.assertEqual(len(raw),row['bytes'])
            self.assertEqual(sha(raw),row['sha256'])

    def test_serialized_widget_ids_are_exact_strings(self):
        for name in ('rewards','victory','victoryNoStars','currencyCell'):
            data=load(f'prefabs/{name}.json')
            for obj in data['objects']:
                self.assertIsInstance(obj['pathId'],str)
                self.assertEqual(str(int(obj['pathId'])),obj['pathId'])
            def visit(v):
                if isinstance(v,dict):
                    for k,c in v.items():
                        if k=='m_PathID':self.assertIsInstance(c,str)
                        visit(c)
                if isinstance(v,list):
                    for c in v:visit(c)
            visit(data)

    def test_png_pixels_and_slice_bounds(self):
        from PIL import Image
        for sprite in load('manifest.json')['sprites']:
            image=Image.open(PACKAGE/sprite['path']).convert('RGBA')
            self.assertEqual(list(image.size),sprite['size'])
            self.assertEqual(sha(image.tobytes()),sprite['rgbaSha256'])
            l,r,t,b=sprite['bordersLTRB'];w,h=image.size
            self.assertLessEqual(l+r,w)
            self.assertLessEqual(t+b,h)
            for use in sprite['uses']:
                self.assertEqual(use['nativeSprite']['name'],sprite['id'])

    def test_matching_atlas_revisions_share_pixels_with_unique_source_keys(self):
        sprites=load('manifest.json')['sprites']
        bars=[s for s in sprites if s['id']=='message_bar']
        self.assertEqual(len(bars),1)
        self.assertEqual(set(u['screen'] for u in bars[0]['uses']),{'rewards','victory','victoryNoStars'})
        self.assertEqual(len(set(s['key'] for s in sprites)),len(sprites))

    def test_embedded_atlas_matches_exact_shared_texture_revision(self):
        src=extractor.Sources(extractor.CACHE)
        atlas=src.tree(src.by_key['sharedUI'][-3876598707914989183])
        for key in ('rewards','victory','victoryNoStars','currencyCell'):
            embedded=src.tree(src.by_key[key][-3876598707914989183])
            self.assertEqual(embedded['mSprites'],atlas['mSprites'])

    def test_rejects_old_prefab_even_when_its_cab_id_is_the_same(self):
        import UnityPy
        src=extractor.Sources(extractor.CACHE)
        old=UnityPy.load(str(extractor.CACHE/'battlepverewardui_view/1be89144b49800000000000000000000/__data'))
        obj=next(o for o in old.objects if o.path_id==-5297404812406499314)
        with self.assertRaisesRegex(ValueError,'Embedded atlas metadata differs'):
            src.atlas(obj,src.tree(obj)['mAtlas'])

    def test_crop_pixels_equal_selected_original_cache_texels(self):
        src=extractor.Sources(extractor.CACHE);images={}
        for sprite in load('manifest.json')['sprites']:
            for use in sprite['uses']:
                ref=use['texture'];key=(ref['source'],ref['pathId'])
                if key not in images:
                    images[key]=src.by_key[ref['source']][int(ref['pathId'])].read().image.convert('RGBA')
                x,y,w,h=use['rect'];crop=images[key].crop((x,y,x+w,y+h))
                self.assertEqual(sha(crop.tobytes()),sprite['rgbaSha256'])

    def test_native_pve_victory_getter_returns_exact_final_victory_literal(self):
        g=load('evidence/native-code.json')
        getter=next(m for m in g['methods'] if m['type']=='BattleControllerPveModule' and m['name']=='get_BattleVictoryKey')
        self.assertEqual(getter['rva'],'0x198fcd0')
        self.assertTrue(any(l['value']=='SET_GS_COMBAT_FINAL_VICTORY' for l in getter['literals']))
        with Path(g['GameAssembly']['path']).open('rb') as file:
            for method in g['methods']:
                raw=bytes.fromhex(method['bytesHex']);file.seek(method['fileOffset'])
                self.assertEqual(file.read(len(raw)),raw)
                self.assertEqual(sha(raw),method['spanSha256'])

    def test_continue_override_is_original_default_not_generic_handler(self):
        rows=load('prefabs/rewards.json')['objects']
        view=next(r['data'] for r in rows if r['class']=='BattlePveRewardView')
        button=next(r['data'] for r in rows if r['pathId']==view['_continueButton']['m_PathID'])
        self.assertEqual(button['_defaultState'],0)
        config=next(c for c in button['_stateConfigs'] if c['_type']==0)
        self.assertEqual(config['_audioEventKey'],'PLAY_UI_BATTLEVICTORY_CONTINUECLICKED')
        self.assertEqual(config['_normalSprite'],'button_64')
        self.assertAlmostEqual(config['_scanlineColor']['g'],.8509804010391235)
        self.assertEqual(extractor.wwise_hash(config['_audioEventKey']),674417274)

    def test_audio_has_exact_empty_victory_event_and_default_continue_graph(self):
        g=load('audio/graph.json')
        events={e['id']:e for e in g['events']}
        self.assertEqual(events[3083728376]['status'],'empty-native-event')
        self.assertEqual(events[3083728376]['actions'],[])
        self.assertEqual([a['id'] for a in events[674417274]['actions']],[684812695,485298725])
        self.assertEqual(events[674417274]['actions'][0]['target'],783886930)
        self.assertEqual(events[569427102]['actions'][0]['target'],418854242)
        self.assertEqual(g['missingMedia'],[])
        self.assertIn(551239909,[m['id'] for m in g['decodedMedia']])
        self.assertEqual(next(m for m in g['decodedMedia'] if m['id']==551239909)['source']['package'],
                         'wwise.audio_assetDownload.pck')

    def test_audio_graph_is_bounded_and_native_payloads_are_pinned(self):
        g=load('audio/graph.json')
        self.assertLess(len(g['objects']),150)
        self.assertGreater(len(g['objects']),50)
        for obj in g['objects']:
            self.assertEqual(sha(bytes.fromhex(obj['nativePayloadHex'])),obj['nativePayloadSha256'])
            self.assertIn(obj['source']['package'],[p['name'] for p in g['packages']])

    def test_decoded_audio_and_original_native_music_branch(self):
        import importlib.util
        spec=importlib.util.spec_from_file_location('audio_reader',ROOT/'tools/extract_quest_toast_native_audio.py')
        aud=importlib.util.module_from_spec(spec);spec.loader.exec_module(aud)
        g=load('audio/graph.json')
        for media in g['decodedMedia']:
            wav=(PACKAGE/media['wav']).read_bytes()
            self.assertEqual(sha(wav),media['wavSha256'])
            self.assertEqual(sha((PACKAGE/media['wem']).read_bytes()),media['wemSha256'])
            info,pcm,values=aud.read_float_wav(wav)
            self.assertEqual(info,media['format'])
            self.assertEqual(sha(pcm),media['pcmSha256'])
        self.assertEqual(g['music']['finalVictoryState']['media'],992408796)
        self.assertIn(992408796,[m['id'] for m in g['decodedMedia']])
        self.assertIn(733992453,[m['id'] for m in g['decodedMedia']])

    def test_unsafe_output_rejected_before_write(self):
        with self.assertRaises(ValueError):
            extractor.write(ROOT/'main.js',b'must never write')

    def test_exact_reference_geometry(self):
        self.assertEqual(extractor.rect_top_left((0,0),(825,660),4),[227.5,30,825,660])
        self.assertEqual(extractor.rect_top_left((0,250),(777,64),7),[251.5,46,777,64])


if __name__=='__main__':unittest.main()
