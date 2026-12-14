"""Synthetic standalone SSE/browser fixture; no account state, game API or port 5185.

Usage: python tools/operation_log_stream_fixture.py --directory BUILD_DIRECTORY
Prints its ephemeral loopback origin as JSON. Terminate this owned fixture only.
"""
import argparse
import json
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'helper'))
import operation_log_stream as stream


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--directory', required=True)
    args = parser.parse_args()
    directory = str(Path(args.directory).resolve(strict=True))
    log_lock = threading.Lock()
    rows = []
    counters = dict(statusReads=0, statusBlocked=False, streamConnections=0, gameCalls=0, otherApi=[], writes=0)

    def snapshot():
        with log_lock:
            return list(rows[-400:])

    def status():
        return dict(busy=True, savedAccounts=[dict(allyCode='111222333', name='Stream Fixture')],
                    profile=dict(allyCode='111222333', name='Stream Fixture', roster=[]),
                    operationLog=snapshot(), operationProgress=None)

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=directory, **kwargs)
        def log_message(self, *args):
            pass
        def allowed(self):
            return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'
        def reply(self, value, code=200):
            raw = json.dumps(value).encode()
            self.send_response(code); self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)
        def do_GET(self):
            parsed = urlsplit(self.path)
            if parsed.path == '/api/status':
                counters['statusReads'] += 1
                if parsed.query == 'blocked=1':
                    counters['statusBlocked'] = True
                    try:
                        time.sleep(4)
                    finally:
                        counters['statusBlocked'] = False
                return self.reply(status())
            if parsed.path == '/fixture/emit':
                query = parse_qs(parsed.query)
                count = min(100, max(1, int(query.get('count', ['1'])[0])))
                with log_lock:
                    for _ in range(count):
                        sequence = (rows[-1]['id'] if rows else 0) + 1
                        item = dict(id=sequence, time=time.time(), message=f'Live fixture event {sequence}',
                                    accountName='Stream Fixture', level='info', category='Other')
                        if query.get('rewards') == ['1']:
                            item['rewardItems'] = [dict(id='credits', name='Credits', category='Currencies',
                                quantity=3, bonus=2, direction='gained', balance=42,
                                loggedClaims=[dict(id=f'grant-{sequence}', quantity=3, bonus=2)]),
                                dict(id='credits', name='Credits', category='Currencies', quantity=7, bonus=1,
                                     direction='spent', balance=34,
                                     loggedClaims=[dict(id=f'spend-{sequence}', quantity=7, bonus=1)])]
                        rows.append(item)
                    last = dict(rows[-1])
                    rows[:] = rows[-400:]
                return self.reply(last)
            if parsed.path == '/fixture/state':
                return self.reply(counters)
            if parsed.path.startswith('/api/'):
                counters['otherApi'].append(parsed.path)
                return self.reply({'error': 'No game/account API in fixture'}, 404)
            return super().do_GET()
        def do_POST(self):
            counters['writes'] += 1
            return self.reply({'error': 'No writes in fixture'}, 405)

    stream.operation_log = SimpleNamespace(snapshot=snapshot)
    stream.operation_progress = SimpleNamespace(snapshot=lambda: None)
    original_serve = stream.serve
    def counted_serve(*args, **kwargs):
        counters['streamConnections'] += 1
        return original_serve(*args, **kwargs)
    stream.serve = counted_serve
    stream.install(SimpleNamespace(Handler=Handler))
    httpd = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    httpd.daemon_threads = True
    origin = f'http://127.0.0.1:{httpd.server_port}'
    stream.trusted = lambda value: value == origin
    print(json.dumps(dict(origin=origin, fixture=True)), flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == '__main__':
    main()
