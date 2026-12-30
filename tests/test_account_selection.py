import io
import json
import threading
import unittest

import account_selection as selection


class SelectionTests(unittest.TestCase):
    def handler(self, codes=None, *, busy=False, nonce='test', origin='http://127.0.0.1:5185'):
        class Handler:
            def allowed(self): return True
            def reply(self, data, code=200): return code, data
            def do_POST(self): return 'original'
        saved = [dict(allyCode=code, name='Player ' + code) for code in ('111222333', '444555666', '777888999')]
        foreground = object()
        state = dict(busy=busy, session=foreground, profile=dict(allyCode='111222333'))
        pending = []
        selection.install(Handler, state, threading.Lock(), lambda: saved,
                          lambda worker, args: pending.append(args), object(), 'test')
        handler = Handler()
        handler.path = '/api/accounts/selected'
        raw = json.dumps(dict(path='/api/action/smart.run', payload=dict(crystalLimit=0),
                              allyCodes=['444555666', '777888999'] if codes is None else codes)).encode()
        handler.headers = {'Origin': origin, 'X-Companion-Nonce': nonce, 'Content-Length': str(len(raw))}
        handler.rfile = io.BytesIO(raw)
        return handler, state, pending, foreground

    def test_only_selected_accounts_are_queued_without_switching_foreground(self):
        handler, state, pending, foreground = self.handler()
        self.assertEqual(handler.do_POST(), (202, dict(running=True, accounts=2)))
        self.assertEqual([row['allyCode'] for row in pending[0][2]], ['444555666', '777888999'])
        self.assertIs(state['session'], foreground)
        self.assertEqual(state['profile']['allyCode'], '111222333')
        self.assertEqual(state['multiRun']['selectedAllyCodes'], ['444555666', '777888999'])
        self.assertEqual(state['multiRun']['crystalLimit'], 0)

    def test_empty_unknown_duplicate_or_malformed_selection_never_becomes_all(self):
        for codes in ([], ['000000000'], ['111222333', '111222333'], '111222333', [None], [[]]):
            with self.subTest(codes=codes):
                handler, _, pending, _ = self.handler(codes)
                self.assertEqual(handler.do_POST()[0], 400)
                self.assertEqual(pending, [])

    def test_busy_or_untrusted_requests_start_no_worker(self):
        for kwargs, code in ((dict(busy=True), 409), (dict(nonce='wrong'), 403),
                             (dict(origin='https://example.com'), 403)):
            handler, _, pending, _ = self.handler(**kwargs)
            self.assertEqual(handler.do_POST()[0], code)
            self.assertEqual(pending, [])

    def test_existing_individual_and_all_routes_remain_owned_by_original_handler(self):
        handler, _, pending, _ = self.handler()
        for path in ('/api/accounts/action', '/api/accounts/run'):
            handler.path = path
            self.assertEqual(handler.do_POST(), 'original')
        self.assertEqual(pending, [])
