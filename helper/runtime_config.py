"""Explicit private-service configuration; local companion defaults stay unchanged."""
import os
from pathlib import Path
from urllib.parse import urlsplit


def server_mode(environ=None):
    return (os.environ if environ is None else environ).get('SWGOH_SERVER_MODE') == '1'


def private_origin(environ=None):
    env = os.environ if environ is None else environ
    if not server_mode(env):
        return None
    value = env.get('SWGOH_PUBLIC_ORIGIN', '')
    if not isinstance(value,str) or value.strip()!=value or any(ord(c)<33 for c in value):
        raise RuntimeError('Configure one exact HTTPS private origin.')
    url = urlsplit(value)
    if (url.scheme != 'https' or not url.hostname or url.username or url.password
            or url.path or url.query or url.fragment or url.port not in (None, 443)):
        raise RuntimeError('Configure one exact HTTPS private origin without a path.')
    return value


def port(environ=None):
    env = os.environ if environ is None else environ
    value = env.get('SWGOH_PORT', '18865' if server_mode(env) else '5185')
    if not value.isdecimal() or not 1024 <= int(value) <= 65535:
        raise RuntimeError('Configure an unprivileged loopback service port.')
    return int(value)


def data_directory(environ=None):
    env = os.environ if environ is None else environ
    if not server_mode(env):
        return Path(env.get('LOCALAPPDATA', str(Path.home()))) / 'SWGoHBrowserCompanion'
    private_origin(env)
    raw = env.get('SWGOH_PRIVATE_DATA_DIR', '')
    value = Path(raw)
    web = Path(__file__).resolve().parent.parent / 'dist'
    if not raw or not value.is_absolute() or value.is_symlink():
        raise RuntimeError('Configure an absolute private data directory.')
    resolved = value.resolve()
    if resolved == web or web in resolved.parents:
        raise RuntimeError('Private data must remain outside the served application.')
    return resolved


def validate(environ=None):
    env = os.environ if environ is None else environ
    result = dict(server=server_mode(env), port=port(env))
    if result['server']:
        result.update(origin=private_origin(env), data=data_directory(env))
    return result


def automation_allowed(environ=None):
    env=os.environ if environ is None else environ
    if not server_mode(env):return True
    if env.get('SWGOH_AUTOMATION_ENABLED')!='1':return False
    try:
        import json
        marker=json.loads((data_directory(env)/'migration-complete.json').read_text(encoding='utf-8'))
        return marker.get('schema')==1 and type(marker.get('accounts')) is int and marker['accounts']>0
    except (OSError,ValueError,TypeError):return False
