"""Pure profiling fixtures: no native/session-store imports or live requests."""
import ast
import copy
import json
import sys
import tempfile
import threading
import time
import types
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'helper'))
import preview_profile as preview


class PreviewProfile(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.work = Path(self.directory.name)
        self.work_patch = patch.object(preview, '_WORK', self.work)
        self.work_patch.start()
        self.addCleanup(self.work_patch.stop)

    def arm(self, contents=''):
        (self.work / preview._FLAG).write_text(contents, encoding='utf-8')

    def report(self):
        return json.loads((self.work / preview._REPORT).read_text(encoding='utf-8'))

    def test_default_is_transparent_and_does_not_initialize_profiler(self):
        value = object()
        calls = []
        def callback(argument, *, setting):
            calls.append((argument, setting))
            return value
        with patch.object(preview, '_new_profiler', side_effect=AssertionError('Unarmed profiling')):
            self.assertIs(preview.run(callback, 'argument', setting=7), value)
        self.assertEqual(calls, [('argument', 7)])
        self.assertEqual(list(self.work.iterdir()), [])

    def test_flag_is_consumed_once_and_contents_cannot_choose_report_path(self):
        unexpected = self.work / 'unexpected-output.json'
        self.arm(json.dumps(dict(output=str(unexpected), nonce='flag-secret-marker')))
        value = object()
        self.assertIs(preview.run(lambda: value), value)
        self.assertFalse((self.work / preview._FLAG).exists())
        self.assertFalse(unexpected.exists())
        report = (self.work / preview._REPORT).read_bytes()
        with patch.object(preview, '_new_profiler', side_effect=AssertionError('Flag reused')):
            self.assertIs(preview.run(lambda: value), value)
        self.assertEqual((self.work / preview._REPORT).read_bytes(), report)
        self.assertEqual(set(self.report()), {'functions'})

    def test_atomic_claim_allows_only_one_concurrent_worker_to_profile(self):
        self.arm()
        barrier = threading.Barrier(8)
        lock = threading.Lock()
        profiler_count = 0
        callback_count = 0
        factory = preview._new_profiler
        def new_profiler():
            nonlocal profiler_count
            with lock:
                profiler_count += 1
            return factory()
        def callback():
            nonlocal callback_count
            with lock:
                callback_count += 1
            return 17
        def worker(_):
            barrier.wait(timeout=10)
            return preview.run(callback)
        with patch.object(preview, '_new_profiler', side_effect=new_profiler), ThreadPoolExecutor(max_workers=8) as executor:
            self.assertEqual(list(executor.map(worker, range(8))), [17] * 8)
        self.assertEqual(profiler_count, 1)
        self.assertEqual(callback_count, 8)
        self.assertTrue(self.report()['functions'])

    def test_report_contains_only_bounded_function_metadata_and_no_values(self):
        secret = 'ARGUMENT_NONCE_SECRET_0123456789'
        namespace = {}
        source = 'def calculate(secret):\n    private_profile = {"nonce": secret}\n    return private_profile["nonce"]\n'
        source += '\n'.join(f'def helper_{i}():\n    return {i}\n' for i in range(100))
        source += '\ndef many(secret):\n    calculate(secret)\n'
        source += '\n'.join(f'    helper_{i}()' for i in range(100))
        source += '\n    return secret\n'
        exec(compile(source, r'C:\private-directory-secret\source-preview.py', 'exec'), namespace)
        self.arm()
        self.assertEqual(preview.run(namespace['many'], secret), secret)
        encoded = (self.work / preview._REPORT).read_text(encoding='utf-8')
        self.assertNotIn(secret, encoded)
        self.assertNotIn('private-directory-secret', encoded)
        self.assertNotIn('private_profile', encoded)
        rows = self.report()['functions']
        self.assertEqual(len(rows), 80)
        allowed = {'filename', 'function', 'line', 'calls', 'selfSeconds', 'cumulativeSeconds'}
        for row in rows:
            self.assertEqual(set(row), allowed)
            self.assertNotIn('/', row['filename'])
            self.assertNotIn('\\', row['filename'])
            self.assertIs(type(row['line']), int)
            self.assertIs(type(row['calls']), int)
            self.assertGreaterEqual(row['calls'], 1)
            self.assertGreaterEqual(row['selfSeconds'], 0)
            self.assertGreaterEqual(row['cumulativeSeconds'], row['selfSeconds'])
        self.assertEqual([r['cumulativeSeconds'] for r in rows], sorted((r['cumulativeSeconds'] for r in rows), reverse=True))

    def test_callback_exceptions_including_base_exceptions_propagate_unchanged(self):
        for failure in (ValueError('exception-secret'), KeyboardInterrupt('exception-secret'), SystemExit(7), BaseException('exception-secret')):
            with self.subTest(kind=type(failure).__name__):
                self.arm()
                def callback():
                    raise failure
                with self.assertRaises(type(failure)) as caught:
                    preview.run(callback)
                self.assertIs(caught.exception, failure)
                self.assertNotIn('exception-secret', (self.work / preview._REPORT).read_text(encoding='utf-8'))

    def test_report_filesystem_failure_does_not_replace_return_or_exception(self):
        value = object()
        self.arm()
        with patch.object(preview.os, 'replace', side_effect=PermissionError('diagnostic-secret')):
            self.assertIs(preview.run(lambda: value), value)
        self.assertFalse((self.work / preview._REPORT).exists())
        self.assertEqual(list(self.work.glob('.preview-profile.*.tmp')), [])
        self.arm()
        failure = BaseException('callback-secret')
        def callback():
            raise failure
        with patch.object(preview, '_write_report', side_effect=OSError('diagnostic-secret')):
            with self.assertRaises(BaseException) as caught:
                preview.run(callback)
        self.assertIs(caught.exception, failure)

    def test_unclaimable_flag_and_unavailable_profiler_do_not_change_callback(self):
        self.arm()
        value = object()
        with patch.object(preview.os, 'rename', side_effect=PermissionError('unreadable flag')), patch.object(preview, '_new_profiler', side_effect=AssertionError('Unexpected profiler')):
            self.assertIs(preview.run(lambda: value), value)
        with patch.object(preview, '_new_profiler', side_effect=RuntimeError('profiler unavailable')):
            self.assertIs(preview.run(lambda: value), value)

    def test_real_enrichment_cache_hit_leaves_flag_for_next_actual_build(self):
        # Execute only the pure seam from its owning source. Loading the full
        # account module would import native/session machinery unnecessarily.
        source = ast.parse((ROOT / 'helper' / 'account_updates.py').read_text(encoding='utf-8'))
        function = next(node for node in source.body if isinstance(node, ast.FunctionDef) and node.name == 'enriched_snapshot')
        events = []
        namespace = dict(copy=copy, time=time,
                         account_planning=types.SimpleNamespace(record=lambda *args: events.append(args[1])))
        exec(compile(ast.Module(body=[function], type_ignores=[]), 'account_updates.py', 'exec'), namespace)
        fake_history = types.ModuleType('telemetry_history')
        fake_history.record_snapshot = lambda _: None
        class Session:
            calls = 0
            def enrich_profile(self, profile):
                self.calls += 1
                return dict(profile, rendered=True)
        session = Session()
        profile = dict(snapshotRevision='fixture', balanceRevision='fixture')
        key = ('scope', 'fixture', 'fixture', '{}', '{}')
        session._account_enriched_cache = (key, dict(profile, cached=True))
        self.arm()
        with patch.dict(sys.modules, telemetry_history=fake_history):
            cached = namespace['enriched_snapshot'](session, profile, 'scope')
            self.assertTrue(cached['cached'])
            self.assertTrue((self.work / preview._FLAG).exists())
            self.assertEqual(session.calls, 0)
            session._account_enriched_cache = None
            built = namespace['enriched_snapshot'](session, profile, 'scope')
        self.assertTrue(built['rendered'])
        self.assertEqual(session.calls, 1)
        self.assertFalse((self.work / preview._FLAG).exists())
        self.assertTrue(self.report()['functions'])
        self.assertIn('previewCacheHits', events)
        self.assertIn('previewBuilds', events)


if __name__ == '__main__':
    unittest.main()
