"""Focused native audio provenance and decode checks. No network/game calls."""
import hashlib
import json
from pathlib import Path
import runpy
import struct
import unittest

ROOT=Path(__file__).resolve().parents[1]
TOOL=runpy.run_path(str(ROOT/'tools/extract_quest_toast_native_audio.py'))
PACKAGE=ROOT/'assets/quest-toast-native/audio'


class NativeQuestAudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest=json.loads((PACKAGE/'manifest.json').read_text())
        cls.graph=json.loads((PACKAGE/'graph-evidence.json').read_text())
        cls.nodes={n['id']:n for n in cls.graph['objects']}

    def test_sources_and_original_media_provenance(self):
        for row in self.manifest['sources']:
            raw=Path(row['path']).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(),row['sha256'])
            entry=row['bank'];bank=raw[entry['offset']:entry['offset']+entry['size']]
            self.assertEqual(hashlib.sha256(bank).hexdigest(),row['bankSha256'])
            records=TOOL['inspect_bank'](bank)
            for node in self.nodes.values():
                if node['source']==row['name']:
                    payload=records[node['id']]['payload']
                    self.assertEqual(payload.hex(),node['nativePayloadHex'])
                    self.assertEqual(hashlib.sha256(payload).hexdigest(),node['nativePayloadSha256'])
            if row['name']=='wwise.audio_sharedUI.pck':
                media=TOOL['embedded_media'](bank)
                for m in self.manifest['media']:
                    expected=raw[m['sourcePackageOffset']:m['sourcePackageOffset']+m['sourceBytes']]
                    actual=(PACKAGE/m['rawPath']).read_bytes()
                    self.assertEqual(expected,actual)
                    self.assertEqual(media[m['id']]['bytes'],actual)
                    self.assertEqual(hashlib.sha256(actual).hexdigest(),m['originalMediaSha256'])

    def test_exact_event_action_target_and_stop_relationship(self):
        expected={
            'Play_UI_toaster_complete_01':(662258591,893354214,'play'),
            'Play_UI_toaster_intro_01':(341576699,765636269,'play'),
            'Play_UI_toaster_outro_01':(751440888,938614573,'play'),
            'Play_UI_toaster_progress_start_01':(582406389,241837230,'play'),
            'Play_UI_toaster_progress_end_01':(108483721,241837230,'stop'),
        }
        self.assertEqual(len(self.manifest['events']),5)
        for event in self.manifest['events']:
            self.assertEqual((event['actionId'],event['targetId'],event['operation']),expected[event['name']])
            payload=bytes.fromhex(self.nodes[event['id']]['nativePayloadHex'])
            self.assertEqual(struct.unpack('<BI',payload),(1,event['actionId']))
            action=bytes.fromhex(self.nodes[event['actionId']]['nativePayloadHex'])
            self.assertEqual(struct.unpack_from('<HI',action),(event['actionType'],event['targetId']))
            self.assertTrue(event['timelineUses'])
        events={e['name']:e for e in self.manifest['events']}
        self.assertEqual(events['Play_UI_toaster_intro_01']['layers'][0]['mediaId'],
                         events['Play_UI_toaster_outro_01']['layers'][0]['mediaId'])
        self.assertEqual(events['Play_UI_toaster_progress_start_01']['layers'][0]['nativeLoopCount'],50)
        self.assertEqual(len(events['Play_UI_toaster_complete_01']['layers']),3)

    def test_authored_gain_pitch_filter_and_bus_chain(self):
        events={e['name']:e for e in self.manifest['events']}
        intro=events['Play_UI_toaster_intro_01']['layers'][0]
        outro=events['Play_UI_toaster_outro_01']['layers'][0]
        self.assertEqual((intro['leafVolumeDb'],intro['staticHierarchyGainDb'],intro['highPassParameter']),(-20,-34,60))
        self.assertEqual((outro['leafVolumeDb'],outro['staticHierarchyGainDb'],outro['highPassParameter']),(-29,-43,49))
        layers=events['Play_UI_toaster_complete_01']['layers']
        self.assertEqual([(l['mediaId'],l['staticHierarchyGainDb'],l['pitchCents']) for l in layers],
                         [(869024121,-38,610),(422387771,-39,760),(200517878,-36,300)])
        for event in self.manifest['events']:
            for layer in event['layers']:
                self.assertEqual(layer['layerOffsetSeconds'],0)
                self.assertEqual(sum(x['volumeDb']+x['busVolumeDb'] for x in layer['gainContributors']),layer['staticHierarchyGainDb'])
                self.assertEqual(layer['ancestorNodeIds'][-1],3803692087)
        self.assertEqual(self.graph['rtpcDefaults']['3673881719']['fValue']['value'],'1.0')
        self.assertTrue(all(n['id']!=867747913 for n in self.graph['objects']))

    def test_browser_formats_frames_channels_and_pcm_hashes(self):
        expected={29994940:(32000,2,68104),200517878:(44100,1,2944),
                  422387771:(48000,2,76009),869024121:(48000,2,28258),1021069278:(44100,1,2893)}
        self.assertEqual(len(self.manifest['media']),5)
        for m in self.manifest['media']:
            fmt,pcm,values=TOOL['read_float_wav']((PACKAGE/m['pcmPath']).read_bytes())
            self.assertEqual((fmt['sampleRate'],fmt['channels'],fmt['frames']),expected[m['id']])
            self.assertEqual(hashlib.sha256(pcm).hexdigest(),m['wav']['pcmSha256'])
            self.assertAlmostEqual(m['wav']['duration'],fmt['frames']/fmt['sampleRate'])
            self.assertGreater(m['wav']['rms'],0)
            self.assertAlmostEqual(max(abs(x) for x in values),m['wav']['peak'])
        for out in self.manifest['outputs']:
            self.assertEqual(hashlib.sha256((PACKAGE/out['path']).read_bytes()).hexdigest(),out['sha256'])

    def test_visual_package_reference_is_unchanged(self):
        cue=ROOT/'assets/quest-toast-native/sound-cues.json'
        self.assertEqual(hashlib.sha256(cue.read_bytes()).hexdigest(),self.manifest['immutableVisualCueFile']['sha256'])
        visual=json.loads((ROOT/'assets/quest-toast-native/manifest.json').read_text())
        for out in visual['outputs']:
            self.assertEqual(hashlib.sha256((ROOT/'assets/quest-toast-native'/out['path']).read_bytes()).hexdigest(),out['sha256'])

    def test_malformed_inputs_and_output_escape_are_rejected(self):
        with self.assertRaises(ValueError):TOOL['pck_entries'](b'not-a-package')
        with self.assertRaises(ValueError):TOOL['inspect_bank'](b'')
        with self.assertRaises(ValueError):TOOL['read_float_wav'](b'not-a-wave')
        with self.assertRaises(ValueError):TOOL['write'](ROOT/'outside-reserved-audio.bin',b'no')


if __name__=='__main__':unittest.main()
