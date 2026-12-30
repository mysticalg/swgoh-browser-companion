"""Explicit saved-account subsets, using the existing multi-account worker."""
import json
import secrets
import sys

from web_origin import trusted


def select_accounts(codes, saved):
    if (type(codes) is not list or not 1 <= len(codes) <= 100
            or any(type(code) is not str for code in codes) or len(set(codes)) != len(codes)):
        raise ValueError('Choose at least one saved account; each account can appear once')
    known = {row['allyCode']: row for row in saved}
    if any(code not in known for code in codes):
        raise ValueError('A selected account is no longer saved; review the selected alts')
    # Preserve the user's explicit selection; never expand an empty/stale list.
    return [dict(known[code]) for code in codes]


def install(handler_class=None, state=None, lock=None, saved_accounts=None,
            launch_worker=None, worker=None, nonce=None):
    if handler_class is None:
        server = sys.modules.get('__main__')
        if getattr(server, 'PORT', None) != __import__('runtime_config').port() or not hasattr(server, 'Handler'):
            return
        handler_class, state, lock = server.Handler, server.state, server.lock
        saved_accounts, launch_worker, worker, nonce = (server.saved_accounts, server.launch_worker,
                                                       server.multi_action_worker, server.NONCE)
    if handler_class.__dict__.get('_account_selection_installed'):
        return
    original = handler_class.do_POST

    def do_POST(self):
        if self.path != '/api/accounts/selected':
            return original(self)
        if not __import__('runtime_config').automation_allowed():
            return self.reply({'error': 'Account automation is currently read-only'}, 423)
        if (not self.allowed() or not trusted(self.headers.get('Origin'))
                or not secrets.compare_digest(self.headers.get('X-Companion-Nonce', ''), nonce)):
            return self.reply({'error': 'Trusted origin and local nonce required'}, 403)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 <= size <= 65536:
                raise ValueError('Request too large')
            body = json.loads(self.rfile.read(size) or b'{}')
            if (type(body) is not dict or set(body) != {'path', 'payload', 'allyCodes'}
                    or type(body['path']) is not str or type(body['payload']) is not dict):
                raise ValueError('Choose an activity, its options and the selected alts')
            from multi_account import SUPPORTED_PATHS
            path, payload = body['path'], body['payload']
            if path.startswith('/api/action/'):
                from actions import ACTIONS
                action = ACTIONS.get(path.removeprefix('/api/action/'))
                if action is None or action.get('internal') or action.get('singleAccountOnly'):
                    raise ValueError('Choose an activity that supports multiple accounts')
            elif path not in SUPPORTED_PATHS:
                raise ValueError('Choose an activity that supports multiple accounts')
            accounts = select_accounts(body['allyCodes'], saved_accounts())
        except (ValueError, TypeError, KeyError):
            return self.reply({'error': 'Choose valid saved alts and a supported activity'}, 400)
        with lock:
            if state.get('busy'):
                return self.reply({'error': 'Another account activity is running'}, 409)
            state.update(busy=True, error=None, multiRun=dict(running=True, path=path,
                selectedAllyCodes=[row['allyCode'] for row in accounts], parallelLimit=len(accounts),
                crystalLimit=payload.get('crystalLimit', 0), accounts=[dict(allyCode=row['allyCode'],
                name=row['name'], current='Starting account') for row in accounts]))
            launch_worker(worker, (path, payload, accounts))
        return self.reply({'running': True, 'accounts': len(accounts)}, 202)

    handler_class.do_POST = do_POST
    handler_class._account_selection_installed = True
