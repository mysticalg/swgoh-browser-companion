"""Local filesystem recovery tests; no game, browser, network, or live dist writes."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock
import wave

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('restore_local_native_audio', ROOT / 'tools/restore_local_native_audio.py')
audio = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(audio)


class LocalNativeAudioRestoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.root = self.base / 'active'
        self.source = self.base / 'original' / 'dist' / 'local-native-audio'
        self.destination = self.root / 'dist' / 'local-native-audio'
        (self.root / 'assets' / 'audio').mkdir(parents=True)
        self.source.mkdir(parents=True)
        rows = []
        for index, (name, (event, media_id)) in enumerate(audio.UI_CUES.items()):
            stream = io.BytesIO()
            with wave.open(stream, 'wb') as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(8000)
                wav.writeframes(bytes([index, 0]) * 80)
            data = stream.getvalue()
            (self.source / name).write_bytes(data)
            rows.append(dict(file=name, event=event, mediaId=media_id, sha256=hashlib.sha256(data).hexdigest()))
        (self.root / 'assets' / 'audio' / 'native-cues.json').write_text(json.dumps(dict(events=rows)))
        self.manifest = dict(version=1, localOnly=True, stateEvent=dict(audio.STATE_EVENT), channels={})
        for kind, event_id in audio.CHANNEL_EVENTS.items():
            data = b'OggS\x00' + kind.encode() * 40
            (self.source / (kind + '.ogg')).write_bytes(data)
            self.manifest['channels'][kind] = dict(url=kind + '.ogg', eventId=event_id,
                                                  sha256=hashlib.sha256(data).hexdigest())
        self.write_manifest()

    def write_manifest(self):
        (self.source / 'manifest.json').write_text(json.dumps(self.manifest))

    def snapshot(self):
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.destination.iterdir() if p.is_file()}

    def test_recovery_copies_only_six_files_and_fast_repeat_needs_no_source_or_git(self):
        (self.source / 'music.wav').write_bytes(b'not requested')
        (self.source / 'unrelated.json').write_bytes(b'not requested')
        self.destination.mkdir(parents=True)
        (self.destination / 'keep.txt').write_bytes(b'preserve')
        real_replace = os.replace
        order = []

        def replace(src, dst):
            order.append(Path(dst).name)
            return real_replace(src, dst)

        with mock.patch.object(audio.os, 'replace', side_effect=replace):
            self.assertEqual(audio.restore(self.root, self.source), 'restored')
        self.assertEqual(order[-1], 'manifest.json')
        expected = set(audio.UI_CUES) | {'music.ogg', 'ambience.ogg', 'manifest.json'}
        self.assertEqual(set(self.snapshot()), expected | {'keep.txt'})
        for name in expected:
            self.assertEqual((self.destination / name).read_bytes(), (self.source / name).read_bytes())
        before = self.snapshot()
        with mock.patch.object(audio, 'worktree_sources', side_effect=AssertionError('no discovery on valid destination')):
            self.assertEqual(audio.restore(self.root), 'already valid')
            self.assertEqual(audio.restore(self.root, self.base / 'absent'), 'already valid')
        self.assertEqual(self.snapshot(), before)

    def test_local_staged_build_junction_inside_checkout_is_supported(self):
        stage = self.root / 'work' / 'served-build'
        stage.mkdir(parents=True)
        link = self.root / 'dist'
        try:
            link.symlink_to(stage, target_is_directory=True)
        except OSError:
            if os.name != 'nt':
                raise
            subprocess.run(['cmd', '/c', 'mklink', '/J', str(link), str(stage)],
                           check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(audio.restore(self.root, self.source), 'restored')
        audio.validated_files(stage / 'local-native-audio', audio.cue_hashes(self.root))
        self.assertEqual(audio.restore(self.root), 'already valid')

    def test_repairs_only_needed_media_preserving_healthy_files_and_unrelated(self):
        audio.restore(self.root, self.source)
        (self.destination / 'menu-open.wav').write_bytes(b'corrupt destination')
        (self.destination / 'ambience.ogg').unlink()
        (self.destination / 'keep.txt').write_bytes(b'untouched')
        before = self.snapshot()
        self.assertEqual(audio.restore(self.root, self.source), 'restored')
        after = self.snapshot()
        for name in ('energy-refill.wav', 'menu-close.wav', 'music.ogg', 'keep.txt'):
            self.assertEqual(before[name], after[name])
        audio.validated_files(self.destination, audio.cue_hashes(self.root))

    def test_zero_byte_destination_media_and_manifest_are_repaired(self):
        self.destination.mkdir(parents=True)
        for name in (*audio.UI_CUES, 'music.ogg', 'ambience.ogg', 'manifest.json'):
            (self.destination / name).touch()
        self.assertEqual(audio.restore(self.root, self.source), 'restored')
        audio.validated_files(self.destination, audio.cue_hashes(self.root))

    def test_invalid_first_registered_source_is_skipped(self):
        with mock.patch.object(audio, 'worktree_sources', return_value=iter([self.base / 'absent', self.source])):
            self.assertEqual(audio.restore(self.root), 'restored')

    def test_corrupt_or_missing_source_media_never_partially_publishes(self):
        for name in [*audio.UI_CUES, 'music.ogg', 'ambience.ogg']:
            with self.subTest(name=name):
                original = (self.source / name).read_bytes()
                (self.source / name).write_bytes(b'corrupt')
                with self.assertRaises(audio.AudioUnavailable):
                    audio.restore(self.root, self.source)
                self.assertFalse(self.destination.exists())
                (self.source / name).unlink()
                with self.assertRaises(audio.AudioUnavailable):
                    audio.restore(self.root, self.source)
                self.assertFalse(self.destination.exists())
                (self.source / name).write_bytes(original)

    def test_wrong_metadata_rejects_before_any_write(self):
        mutations = [
            lambda m: m.update(version=2), lambda m: m.update(version=True),
            lambda m: m.update(localOnly=False),
            *[lambda m, key=key: m['stateEvent'].update({key: 0}) for key in ('id', 'group', 'state')],
            lambda m: m['stateEvent'].update(name='SET_GS_LOGIN'),
            lambda m: m['stateEvent'].update(id=3554964874.0),
            *[lambda m, kind=kind: m['channels'][kind].update(eventId=1) for kind in ('music', 'ambience')],
            lambda m: m['channels']['music'].update(sha256='not-a-sha'),
            lambda m: m['channels']['music'].update(sha256='0' * 64),
            lambda m: m['channels']['music'].update(url='ambience.ogg'),
        ]
        original = json.dumps(self.manifest)
        for mutation in mutations:
            with self.subTest(mutation=mutation):
                self.manifest = json.loads(original)
                mutation(self.manifest)
                self.write_manifest()
                with self.assertRaises(audio.AudioUnavailable):
                    audio.restore(self.root, self.source)
                self.assertFalse(self.destination.exists())

    def test_manifest_path_escapes_and_non_ogg_names_rejected(self):
        for name in ('../outside.ogg', '..\\outside.ogg', '/outside.ogg', 'C:\\outside.ogg',
                     'https://example.invalid/audio.ogg', '//server/audio.ogg',
                     'nested/music.ogg', 'music.ogg?x=1', 'music.wav', 'music.mp3'):
            with self.subTest(name=name):
                self.manifest['channels']['music']['url'] = name
                self.write_manifest()
                with self.assertRaises(audio.AudioUnavailable):
                    audio.restore(self.root, self.source)
                self.assertFalse(self.destination.exists())

    def test_invalid_source_leaves_existing_destination_byte_and_mtime_exact(self):
        audio.restore(self.root, self.source)
        (self.destination / 'menu-open.wav').write_bytes(b'old bad bytes')
        (self.destination / 'keep.txt').write_bytes(b'unrelated')
        before = self.snapshot()
        (self.source / 'ambience.ogg').write_bytes(b'bad source')
        with self.assertRaises(audio.AudioUnavailable):
            audio.restore(self.root, self.source)
        self.assertEqual(self.snapshot(), before)

    def test_missing_sources_and_git_failure_are_bounded(self):
        with self.assertRaises(audio.AudioUnavailable):
            audio.restore(self.root, self.base / 'absent')
        with mock.patch.object(audio, 'worktree_sources', return_value=iter(())):
            with self.assertRaises(audio.AudioUnavailable):
                audio.restore(self.root)
        for failure in (FileNotFoundError(), subprocess.TimeoutExpired('git', 5)):
            with mock.patch.object(audio, 'restore', side_effect=failure), mock.patch('sys.stderr', new_callable=io.StringIO) as err:
                self.assertEqual(audio.main([]), 1)
                self.assertEqual(len(err.getvalue().splitlines()), 1)
                self.assertLess(len(err.getvalue()), 120)
        self.assertFalse(self.destination.exists())

    def test_malformed_cue_metadata_is_rejected(self):
        path = self.root / 'assets' / 'audio' / 'native-cues.json'
        original = json.loads(path.read_text())
        for invalid in ('not json', '[]', '{"events": {}}',
                        json.dumps({'events': [{'file': []}, {}, {}]})):
            with self.subTest(invalid=invalid):
                path.write_text(invalid)
                with self.assertRaises(audio.AudioUnavailable):
                    audio.restore(self.root, self.source)
                self.assertFalse(self.destination.exists())
        original['events'][0]['sha256'] = '0' * 64
        path.write_text(json.dumps(original))
        with self.assertRaises(audio.AudioUnavailable):
            audio.restore(self.root, self.source)
        self.assertFalse(self.destination.exists())

    def test_explicit_network_paths_rejected_without_discovery(self):
        for path in ('\\\\server\\share', '//server/share', 'https://example.invalid/audio'):
            with self.assertRaises(audio.AudioUnavailable):
                audio.restore(self.root, path)
        self.assertFalse(self.destination.exists())

    def test_publish_failure_rolls_back_without_partial_manifest(self):
        self.destination.mkdir(parents=True)
        (self.destination / 'energy-refill.wav').write_bytes(b'previous')
        (self.destination / 'manifest.json').write_bytes(b'previous manifest')
        (self.destination / 'keep.txt').write_bytes(b'unrelated')
        before = {name: payload for name, (payload, _) in self.snapshot().items()}
        real_replace = os.replace
        calls = 0

        def fail_once(src, dst):
            nonlocal calls
            calls += 1
            if calls == 3:
                raise OSError('simulated publish failure')
            return real_replace(src, dst)

        with mock.patch.object(audio.os, 'replace', side_effect=fail_once):
            with self.assertRaises(OSError):
                audio.restore(self.root, self.source)
        self.assertEqual({name: payload for name, (payload, _) in self.snapshot().items()}, before)
        self.assertFalse(any(p.is_dir() for p in self.destination.iterdir()))

    def test_same_repository_git_worktree_discovery_with_spaces(self):
        # Real local Git registry, including an unavailable worktree before the valid one.
        original = self.base / 'original repo'
        subprocess.run(['git', 'init', '-q', str(original)], check=True, capture_output=True)
        subprocess.run(['git', '-C', str(original), '-c', 'user.name=Audio test',
                        '-c', 'user.email=audio@example.invalid', 'commit', '--allow-empty', '-qm', 'fixture'],
                       check=True, capture_output=True)
        active = self.base / 'active linked tree'
        subprocess.run(['git', '-C', str(original), 'worktree', 'add', '--detach', str(active)],
                       check=True, capture_output=True)
        unavailable = self.base / 'empty linked tree'
        subprocess.run(['git', '-C', str(original), 'worktree', 'add', '--detach', str(unavailable)],
                       check=True, capture_output=True)
        (active / 'assets' / 'audio').mkdir(parents=True)
        (active / 'assets' / 'audio' / 'native-cues.json').write_bytes(
            (self.root / 'assets' / 'audio' / 'native-cues.json').read_bytes())
        # Use the active tree's sibling within this real registry, never unrelated folders.
        target = original / 'dist' / 'local-native-audio'
        target.mkdir(parents=True)
        for file in self.source.iterdir():
            (target / file.name).write_bytes(file.read_bytes())
        candidates = list(audio.worktree_sources(active.resolve()))
        self.assertIn(target, candidates)
        self.assertNotIn(self.source, candidates)
        self.assertEqual(audio.restore(active), 'restored')
        audio.validated_files(active / 'dist' / 'local-native-audio', audio.cue_hashes(active))

    def test_symlink_media_escape_rejected(self):
        outside = self.base / 'outside.ogg'
        outside.write_bytes((self.source / 'music.ogg').read_bytes())
        (self.source / 'music.ogg').unlink()
        try:
            (self.source / 'music.ogg').symlink_to(outside)
        except OSError:
            self.skipTest('OS does not permit symlinks')
        with self.assertRaises(audio.AudioUnavailable):
            audio.restore(self.root, self.source)
        self.assertFalse(self.destination.exists())

    def test_launcher_runs_repair_before_server_without_failure_gate(self):
        launcher = (ROOT / 'Start Local Companion.cmd').read_text()
        self.assertLess(launcher.index('python tools\\restore_local_native_audio.py'), launcher.index('python helper\\server.py'))
        self.assertNotIn('&&', launcher)
        self.assertNotIn('exit /b', launcher.lower())


if __name__ == '__main__':
    unittest.main()
