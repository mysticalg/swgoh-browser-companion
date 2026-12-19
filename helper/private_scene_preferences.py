"""Two fixed scene preferences in private service state; no runtime singleton.

This module does not expose HTTP, nonce/session handling, history, or accounts.
The existing protected browser-settings route can call this store after its
normal origin/auth/nonce checks. No preference implies a renderer capability.
"""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import stat
import threading
import uuid

import runtime_config

SCENE_PREFERENCE_VALUES = {
    'swgoh-scene-view-v1': frozenset(('cantina', 'roster-room', 'ship-hangar')),
    'swgoh-cantina-variant-v1': frozenset(('modern', 'classic')),
}
_NAME = 'scene-preferences.json'
_MAX_BYTES = 4096
_LOCKS = {}
_REGISTRY_LOCK = threading.Lock()


def validate_scene_preferences(values):
    """Strict patch validator. Reject extra keys rather than silently importing."""
    if type(values) is not dict or len(values) > 2:
        raise ValueError('Only the two scene preference keys are accepted')
    for key, value in values.items():
        if type(key) is not str or key not in SCENE_PREFERENCE_VALUES or type(value) is not str or value not in SCENE_PREFERENCE_VALUES[key]:
            raise ValueError('Unsupported scene preference key or enum')
    return dict(values)


def _pairs(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('Duplicate scene preference fields')
        value[key] = item
    return value


def _no_links(path):
    for entry in (path, *path.parents):
        if entry.is_symlink() or getattr(entry, 'is_junction', lambda: False)():
            raise ValueError('Linked private scene preference paths are refused')


def _private_info(info, directory=False):
    if not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
        raise ValueError('Private scene preference path has unexpected type')
    if os.name == 'posix':
        if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
            raise ValueError('Private scene preferences require service ownership and private permissions')
        if not directory and info.st_nlink != 1:
            raise ValueError('Linked private scene preference files are refused')


class PrivateScenePreferences:
    """Explicit server-mode store rooted by runtime_config.data_directory().

    read() never creates a directory. update() atomically merges only fixed
    enums, fsyncs the 0600 file and its parent where supported. An empty store
    has no inferred Modern capability/default and does not modify other files.
    """

    def __init__(self, environ=None, *, web_roots=()):
        env = os.environ if environ is None else dict(environ)
        if not runtime_config.server_mode(env):
            raise ValueError('Private scene preference files require server mode')
        raw = Path(env.get('SWGOH_PRIVATE_DATA_DIR', ''))
        if not raw.is_absolute() or '..' in raw.parts:
            raise ValueError('Absolute private state directory required')
        _no_links(raw)
        self.directory = runtime_config.data_directory(env)
        roots = [Path(__file__).resolve().parent.parent, *(Path(value).resolve() for value in web_roots)]
        if self.directory == Path(self.directory.anchor) or any(self.directory == root or root in self.directory.parents for root in roots):
            raise ValueError('Scene preferences must remain outside every served application path')
        self.path = self.directory / _NAME
        with _REGISTRY_LOCK:
            self._lock = _LOCKS.setdefault(os.path.normcase(str(self.directory)), threading.RLock())

    @contextmanager
    def _directory(self, create=False):
        _no_links(self.directory)
        if create:
            self.directory.mkdir(mode=0o700, exist_ok=True)
        if not self.directory.exists():
            yield None
            return
        _private_info(self.directory.lstat(), directory=True)
        if os.name == 'posix':
            fd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                _private_info(os.fstat(fd), directory=True)
                yield fd
            finally:
                os.close(fd)
        else:
            yield None

    def _read(self, directory_fd=None):
        _no_links(self.path)
        try:
            _private_info(self.path.lstat())
            if directory_fd is not None:
                fd = os.open(_NAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
            else:
                fd = os.open(self.path, os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
        except FileNotFoundError:
            return {'schema': 1, 'values': {}}
        with os.fdopen(fd, 'rb') as source:
            _private_info(os.fstat(source.fileno()))
            raw = source.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            raise ValueError('Scene preference file exceeds bound')
        try:
            document = json.loads(raw.decode('utf-8'), object_pairs_hook=_pairs)
        except (ValueError, UnicodeError):
            raise ValueError('Invalid private scene preference document') from None
        if type(document) is not dict or set(document) != {'schema', 'values'} or type(document['schema']) is not int or document['schema'] != 1:
            raise ValueError('Unsupported private scene preference schema')
        return {'schema': 1, 'values': validate_scene_preferences(document['values'])}

    def read(self):
        with self._lock:
            with self._directory() as fd:
                return self._read(fd)

    def update(self, values, *, overwrite=True):
        """Merge a validated patch; overwrite=False seeds only absent keys."""
        clean = validate_scene_preferences(values)
        if type(overwrite) is not bool:
            raise ValueError('Boolean merge policy required')
        with self._lock:
            # Empty imports are read-only and cannot accidentally create state.
            if not clean:
                return self.read()
            with self._directory(create=True) as directory_fd:
                old = self._read(directory_fd)
                merged = dict(old['values'])
                for key, value in clean.items():
                    if overwrite or key not in merged:
                        merged[key] = value
                document = {'schema': 1, 'values': merged}
                if document == old:
                    return document
                raw = (json.dumps(document, sort_keys=True, separators=(',', ':')) + '\n').encode('utf-8')
                temporary = '.' + _NAME + '.' + uuid.uuid4().hex
                full = self.directory / temporary
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_BINARY', 0)
                fd = None
                try:
                    fd = os.open(temporary if directory_fd is not None else full, flags, 0o600,
                                 **({'dir_fd': directory_fd} if directory_fd is not None else {}))
                    with os.fdopen(fd, 'wb') as output:
                        fd = None
                        if os.name == 'posix':
                            os.fchmod(output.fileno(), 0o600)
                        output.write(raw)
                        output.flush()
                        os.fsync(output.fileno())
                    _no_links(self.path)
                    if directory_fd is not None:
                        os.replace(temporary, _NAME, src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
                        os.fsync(directory_fd)
                    else:
                        _no_links(self.directory)
                        os.replace(full, self.path)
                finally:
                    if fd is not None:
                        os.close(fd)
                    try:
                        if directory_fd is not None:
                            os.unlink(temporary, dir_fd=directory_fd)
                        else:
                            full.unlink()
                    except FileNotFoundError:
                        pass
                return document

    def set_preference(self, key, value):
        return self.update({key: value})
