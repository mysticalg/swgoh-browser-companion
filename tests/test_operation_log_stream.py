"""Real standalone loopback SSE fixture. Never import/start helper.server."""
import http.client
import json
import sys
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import operation_log_stream as stream


def row(sequence, **extra):
    return dict(id=sequence, time=1700000000 + sequence, message=f'Public event {sequence}', level='info', **extra)


class BatchTests(unittest.TestCase):
    def test_cursor_batches_are_bounded_and_history_gap_is_explicit(self):
        rows = [row(i) for i in range(101, 501)]
        reset, batch = stream.read_batch(rows, 1)
        self.assertEqual(reset['reason'], 'history-missed')
        self.assertEqual(reset['afterSequence'], 100)
        self.assertEqual((len(batch['rows']), batch['afterSequence'], batch['latestSequence'], batch['hasMore']), (40, 140, 500, True))
        self.assertIsNone(stream.read_batch(rows, 100)[0])
        self.assertEqual(stream.read_batch(rows, 500)[1]['rows'], [])
        self.assertEqual(stream.read_batch(rows, 999)[0]['reason'], 'sequence-reset')

    def test_new_generation_resets_even_when_new_sequence_has_caught_up(self):
        reset, batch = stream.read_batch([row(300), row(301)], 300, '0' * 32)
        self.assertEqual(reset['reason'], 'generation-changed')
        self.assertEqual([r['id'] for r in batch['rows']], [300, 301])
        self.assertIsNone(stream.read_batch([row(300)], 300, stream.capability()['generation'])[0])
        self.assertEqual(stream.read_batch([], 300)[0]['afterSequence'], 0)

    def test_projection_preserves_reward_evidence_and_removes_nonpublic_trees(self):
        reward = dict(id='unitshard_VADER', name='Vader shards', quantity=5, bonus=2, icon='portrait:vader',
                      category='Unit Shards', direction='gained', balance=10,
                      loggedClaims=[dict(id='grant-1', quantity=5, bonus=2, raw='PRIVATE')], session={'token': 'PRIVATE'})
        original = row(1, accountName='Alt <1>', accountCode='123456789', receiptId='receipt-1',
                       rewardItems=[reward], session={'token': 'PRIVATE'}, rawBattleData='PRIVATE',
                       progress=dict(id='run', running=True, requests=2, stage={'completed': 1, 'total': 4},
                                     lastRequest={'method': 'PlayerRpc.GetInitialData', 'payload': 'PRIVATE'}, raw='PRIVATE'))
        public = stream.read_batch([original])[1]['rows'][0]
        self.assertEqual(public['rewardItems'][0]['loggedClaims'], [dict(id='grant-1', quantity=5, bonus=2)])
        self.assertEqual(public['rewardItems'][0]['bonus'], 2)
        self.assertEqual(public['accountName'], 'Alt <1>')
        self.assertNotIn('PRIVATE', json.dumps(public))
        self.assertIn('PRIVATE', json.dumps(original))  # No source mutation.
        self.assertEqual(stream.public_row(row(2, accountName='x'))['id'], 2)

    def test_text_and_progress_are_bounded_and_credentials_redacted(self):
        value = row(1, progress=dict(path=['scope'] * 100, error='token=secret', elapsedSeconds=float('nan')))
        value['message'] = 'https://name:secret@private.invalid/?token=secret authid=hidden ' + 'x' * 900
        public = stream.public_row(value)
        serialized = json.dumps(public, allow_nan=False)
        self.assertNotIn('secret', serialized)
        self.assertNotIn('hidden', serialized)
        self.assertLessEqual(len(public['message']), 800)
        self.assertEqual(len(public['progress']['path']), 32)

    def test_install_is_idempotent_and_status_errors_and_other_routes_unchanged(self):
        class Handler:
            def do_GET(self):
                return self.reply({'legacy': True}, getattr(self, 'code', 200))
            def reply(self, data, code=200):
                return code, data
        server = SimpleNamespace(Handler=Handler)
        self.assertTrue(stream.install(server))
        original = Handler.do_GET
        self.assertFalse(stream.install(server))
        self.assertIs(Handler.do_GET, original)
        h = Handler(); h.path = '/api/status'
        self.assertTrue(h.do_GET()[1]['operationLogStream']['supported'])
        self.assertNotIn('operationLogStream', h.__dict__)
        h.code = 403
        self.assertEqual(h.do_GET(), (403, {'legacy': True}))
        h.path = '/unrelated'; h.code = 200
        self.assertEqual(h.do_GET(), (200, {'legacy': True}))
        self.assertFalse(stream.install(SimpleNamespace()))

    def test_compact_status_outer_projection_composes_in_both_orders(self):
        import status_transport
        for order in ('stream-first', 'stream-last'):
            with self.subTest(order=order):
                class Handler:
                    def do_GET(self):
                        return self.reply({'savedAccounts': [], 'profile': {'roster': []}}) if self.path == '/api/status' else self.reply({'error': 'unknown'}, 404)
                    def reply(self, data, code=200):
                        return code, data
                server = SimpleNamespace(Handler=Handler)
                if order == 'stream-first':
                    stream.install(server); status_transport.install(Handler)
                else:
                    status_transport.install(Handler); stream.install(server)
                h = Handler(); h.path = '/api/status?view=compact-v1'
                code, value = h.do_GET()
                self.assertEqual(code, 200)
                self.assertEqual(value['operationLogStream']['path'], stream.PATH)
                self.assertEqual(value['statusTransport']['view'], 'compact-v1')
                self.assertEqual(h.path, '/api/status?view=compact-v1')


class SSETests(unittest.TestCase):
    def setUp(self):
        self.rows = []
        self.log_lock = threading.Lock()
        self.state_lock = threading.Lock()
        self.status_started = threading.Event()
        self.status_release = threading.Event()
        self.block_status = False
        self.full_reads = 0
        self.game_calls = 0
        self.snapshots = 0
        self.requests = []
        self.progress = None
        self.finished = threading.Event()
        self.connections = []
        fixture = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def allowed(self):
                return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'
            def reply(self, data, code=200):
                raw = json.dumps(data).encode()
                self.send_response(code); self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)
            def do_GET(self):
                fixture.requests.append(self.path)
                if self.path == '/api/status':
                    fixture.full_reads += 1
                    if fixture.block_status:
                        with fixture.state_lock:
                            fixture.status_started.set(); fixture.status_release.wait(3)
                    return self.reply({'busy': True, 'profile': {'roster': ['expensive-public-roster']}})
                return self.reply({'error': 'unknown'}, 404)
            def finish(self):
                try:
                    super().finish()
                finally:
                    if self.path.startswith(stream.PATH):
                        fixture.finished.set()

        stream.install(SimpleNamespace(Handler=Handler))
        self.httpd = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.httpd.daemon_threads = True
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.patches = [patch.object(stream, 'operation_log', SimpleNamespace(snapshot=self.snapshot)),
                        patch.object(stream, 'operation_progress', SimpleNamespace(snapshot=lambda: self.progress)),
                        patch.object(stream, 'trusted', side_effect=lambda origin: origin == 'https://fixture.invalid')]
        for item in self.patches:
            item.start()
        self.thread.start()

    def tearDown(self):
        self.status_release.set()
        for conn, response in self.connections:
            response.close(); conn.close()
        self.httpd.shutdown(); self.httpd.server_close(); self.thread.join(2)
        for item in reversed(self.patches):
            item.stop()

    def snapshot(self):
        with self.log_lock:
            self.snapshots += 1
            return list(self.rows[-400:])

    def connect(self, path=stream.PATH, headers=None):
        conn = http.client.HTTPConnection('127.0.0.1', self.httpd.server_port, timeout=2)
        conn.request('GET', path, headers=headers or {})
        response = conn.getresponse()
        self.connections.append((conn, response))
        return conn, response

    def event(self, response, kind=None):
        while True:
            frame = {}
            while True:
                line = response.readline().decode().rstrip('\r\n')
                if not line:
                    break
                key, _, value = line.partition(':')
                frame[key] = value.lstrip()
            if 'event' in frame and (kind is None or frame['event'] == kind):
                frame['data'] = json.loads(frame['data'])
                return frame

    def test_headers_public_status_capability_and_progress(self):
        _, status = self.connect('/api/status')
        data = json.loads(status.read())
        self.assertEqual(data['operationLogStream'], stream.capability())
        self.progress = dict(id='run', running=True, requests=4, privateSession='NEVER')
        _, response = self.connect()
        self.assertEqual(response.status, 200)
        self.assertTrue(response.getheader('Content-Type').startswith('text/event-stream'))
        self.assertEqual(response.getheader('Cache-Control'), 'no-store')
        self.assertEqual(response.getheader('X-Accel-Buffering'), 'no')
        frame = self.event(response, 'progress')
        self.assertEqual(frame['data']['operationProgress']['requests'], 4)
        self.assertNotIn('id', frame)  # Progress must not advance reconnect cursor.
        self.assertNotIn('NEVER', json.dumps(frame))
        self.progress = None
        self.assertIsNone(self.event(response, 'progress')['data']['operationProgress'])

    def test_logs_arrive_while_full_status_holds_state_lock_and_no_game_api_is_called(self):
        self.block_status = True
        status_done = threading.Event()
        def status_read():
            _, response = self.connect('/api/status')
            response.read(); status_done.set()
        status_thread = threading.Thread(target=status_read, daemon=True); status_thread.start()
        self.assertTrue(self.status_started.wait(1))
        _, response = self.connect()
        self.event(response, 'progress')
        with self.log_lock:
            self.rows.append(row(1, accountName='Fixture', rewardItems=[dict(id='credits', quantity=3)]))
        emitted = time.monotonic()
        frame = self.event(response, 'rows')
        latency = time.monotonic() - emitted
        self.assertEqual(frame['data']['rows'][0]['id'], 1)
        self.assertLess(latency, .7)  # Generous scheduling margin; configured poll is 100ms.
        self.assertTrue(self.state_lock.locked())
        self.assertFalse(status_done.is_set())
        self.assertEqual(self.full_reads, 1)
        self.assertEqual(self.game_calls, 0)
        self.assertEqual(self.requests, ['/api/status'])  # Stream bypassed legacy handler.
        self.status_release.set(); status_thread.join(2)

    def test_backlog_in_small_batches_last_event_id_wins_and_gap_reset(self):
        self.rows = [row(i) for i in range(1, 86)]
        _, response = self.connect(stream.PATH + '?after=1', {'Last-Event-ID': '4'})
        frames = [self.event(response, 'rows') for _ in range(3)]
        self.assertEqual([len(frame['data']['rows']) for frame in frames], [40, 40, 1])
        self.assertEqual([frame['id'] for frame in frames], ['44', '84', '85'])
        self.assertEqual(frames[0]['data']['rows'][0]['id'], 5)
        conn, response = self.connect(stream.PATH + '?after=1')
        self.rows = [row(i) for i in range(100, 501)]
        reset = self.event(response, 'reset')
        self.assertEqual(reset['data']['reason'], 'history-missed')
        self.assertEqual(reset['data']['afterSequence'], 100)
        self.assertEqual(self.event(response, 'rows')['data']['rows'][0]['id'], 101)

    def test_writes_and_waits_do_not_hold_log_or_main_state_lock(self):
        original = stream._write
        written = threading.Event()
        def checked(*args, **kwargs):
            self.assertTrue(self.log_lock.acquire(False))
            self.log_lock.release()
            self.assertTrue(self.state_lock.acquire(False))
            self.state_lock.release()
            original(*args, **kwargs); written.set()
        with patch.object(stream, '_write', side_effect=checked):
            _, response = self.connect()
            self.event(response, 'progress')
            self.assertTrue(written.wait(1))
            with self.log_lock:
                self.rows.append(row(1))
            self.assertEqual(self.event(response, 'rows')['id'], '1')

    def test_invalid_host_origin_and_cursor_are_rejected_before_snapshots(self):
        for headers, suffix, expected in [({'Host': 'untrusted.invalid'}, '', 403),
                ({'Origin': 'https://other.invalid'}, '', 403),
                ({}, '?after=-1', 400), ({}, '?after=1&after=2', 400),
                ({}, '?after=', 400), ({}, '?after=9007199254740992', 400),
                ({}, '?generation=bad', 400), ({}, '?token=secret', 400),
                ({'Last-Event-ID': 'bad'}, '', 400)]:
            with self.subTest(headers=headers, suffix=suffix):
                _, response = self.connect(stream.PATH + suffix, headers)
                self.assertEqual(response.status, expected); response.read()
        self.assertEqual(self.snapshots, 0)
        _, response = self.connect(headers={'Origin': 'https://fixture.invalid'})
        self.assertEqual(response.status, 200)

    def test_quiet_stream_keepalive_and_client_disconnect_finish_cleanly(self):
        with patch.object(stream, 'KEEPALIVE_SECONDS', .15):
            conn, response = self.connect()
            self.event(response, 'progress')
            self.assertEqual(response.readline().decode().strip(), ': keepalive')
            response.close(); conn.close()
            self.assertTrue(self.finished.wait(.8))

    def test_snapshot_error_sends_safe_unavailable_and_closes(self):
        with patch.object(stream, 'operation_log', SimpleNamespace(snapshot=lambda: (_ for _ in ()).throw(RuntimeError('token=PRIVATE')))):
            _, response = self.connect()
            frame = self.event(response, 'unavailable')
            self.assertEqual(frame['data']['reason'], 'snapshot-unavailable')
            self.assertNotIn('PRIVATE', json.dumps(frame))
            self.assertEqual(response.read(), b'')


if __name__ == '__main__':
    unittest.main()
