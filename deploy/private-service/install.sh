#!/usr/bin/env bash
# Reviewed installer only: never sources arguments, changes another service,
# replaces an Nginx site, imports accounts, or enables game automation.
set -Eeuo pipefail
umask 077
if [[ $# -ne 4 ]]; then
  printf '%s\n' 'Usage: install.sh BUNDLE_TAR SHA256 HTTPS_ORIGIN BASIC_HASH_FILE' >&2
  exit 2
fi
if [[ ${EUID} -ne 0 ]]; then
  printf '%s\n' 'Run the reviewed installer as root on the private Linux server.' >&2
  exit 2
fi
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
exec python3 - "$1" "$2" "$3" "$4" "$SCRIPT_DIR" <<'PY_INSTALLER'
import contextlib
import hashlib
import ipaddress
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import shutil
import socket
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
from urllib.parse import urlsplit

MARKER = b'Managed by swgoh-private-service installer v1\n'
BASE = Path('/opt/swgoh-companion')
DATA = Path('/var/lib/swgoh-companion')
CONFIG = Path('/etc/swgoh-companion')
UNIT = Path('/etc/systemd/system/swgoh-companion.service')
SNIPPET = Path('/etc/nginx/snippets/swgoh-companion-private.conf')
SERVICE = 'swgoh-companion.service'
MAX_BUNDLE_BYTES = 4 * 1024**3
MAX_MEMBERS = 200000
REQUIRED = {'app/helper/server.py', 'app/dist/index.html', 'app/assets/roster/catalogue.json'}


class InstallError(RuntimeError):
    pass


def origin_value(value):
    if not isinstance(value, str) or len(value) > 255 or not re.fullmatch(r'https://[a-z0-9.\[\]:-]+', value):
        raise InstallError('Use one canonical HTTPS origin without a path or credentials.')
    try:
        parsed = urlsplit(value)
        if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment or parsed.port not in (None, 443):
            raise ValueError
        host = parsed.hostname
        try:
            ipaddress.ip_address(host)
        except ValueError:
            if len(host) > 253 or any(not re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', label) for label in host.split('.')):
                raise ValueError
    except ValueError:
        raise InstallError('Use one canonical HTTPS origin without a path or credentials.') from None
    return value


def read_regular(path, maximum, *, root_owned=False):
    path = Path(path)
    if path.is_symlink():
        raise InstallError('Symlink input/configuration refused.')
    descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(descriptor, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > maximum or root_owned and (info.st_uid != 0 or info.st_mode & 0o022):
            raise InstallError('Unexpected file type, size, permissions or ownership.')
        return stream.read(maximum + 1)


def basic_records(path):
    if not Path(path).is_absolute():
        raise InstallError('Basic hash file must be an absolute private file path.')
    raw = read_regular(path, 16384)
    try:
        lines = raw.decode('ascii').splitlines()
    except UnicodeError:
        raise InstallError('Basic authentication requires SHA512-crypt htpasswd records.') from None
    expression = re.compile(r'([A-Za-z0-9][A-Za-z0-9_.-]{0,63}):\$6\$(?:rounds=([1-9][0-9]{3,8})\$)?[./A-Za-z0-9]{1,16}\$[./A-Za-z0-9]{86}')
    if not 1 <= len(lines) <= 32:
        raise InstallError('Supply between one and 32 SHA512-crypt htpasswd records.')
    names = set()
    for line in lines:
        match = expression.fullmatch(line)
        if not match or match[1] in names or match[2] and not 1000 <= int(match[2]) <= 999999999:
            raise InstallError('Invalid or duplicate SHA512-crypt htpasswd record.')
        names.add(match[1])
    return ('\n'.join(lines) + '\n').encode('ascii')


def browser_access_mode():
    """Read only the server owner's marker, never a bundle/environment preference.

    Root-owned, non-writable ancestors make path traversal stable against other
    users; O_NOFOLLOW also protects the final open. Never downgrade an invalid
    or disappearing marker to the absent-marker legacy default.
    """
    if not CONFIG.is_absolute():
        raise InstallError('Browser access configuration must be absolute.')
    for directory in reversed((CONFIG, *CONFIG.parents)):
        try:
            info = directory.lstat()
        except FileNotFoundError:
            if directory == CONFIG:
                return 'basic'  # Fresh server: no configuration or marker yet.
            raise InstallError('Browser access configuration parent is missing.') from None
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise InstallError('Browser access configuration parent is insecure.')
    path = CONFIG / 'browser-access-mode.json'
    try:
        before = path.lstat()
    except FileNotFoundError:
        return 'basic'
    try:
        descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0))
        with os.fdopen(descriptor, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(before.st_mode) or not stat.S_ISREG(info.st_mode)
                    or (before.st_dev, before.st_ino) != (info.st_dev, info.st_ino)
                    or info.st_nlink != 1 or info.st_uid != 0
                    or stat.S_IMODE(info.st_mode) not in (0o400, 0o600)
                    or info.st_size > 512):
                raise InstallError('Browser access marker type, ownership, permissions or size is invalid.')
            raw = stream.read(513)
    except OSError:
        raise InstallError('Browser access marker could not be read securely.') from None
    def unique_fields(pairs):
        values = {}
        for key, value in pairs:
            if key in values:
                raise ValueError('Duplicate field')
            values[key] = value
        return values
    try:
        value = json.loads(raw.decode('utf-8'), object_pairs_hook=unique_fields)
    except (UnicodeError, ValueError):
        raise InstallError('Browser access marker must contain strict schema1 open-mode JSON.') from None
    if (len(raw) > 512 or not isinstance(value, dict) or set(value) != {'schema', 'mode'}
            or type(value['schema']) is not int or value['schema'] != 1 or value['mode'] != 'open'):
        raise InstallError('Browser access marker must contain strict schema1 open-mode JSON.')
    return 'open'


def archive_members(archive):
    members, names, total = [], set(), 0
    for member in archive:
        name = member.name.rstrip('/')
        path = PurePosixPath(name)
        if (not name or len(name) > 512 or '\\' in name or any(ord(c) < 32 for c in name)
                or path.is_absolute() or '..' in path.parts or path.as_posix() != name or name in names):
            raise InstallError('Noncanonical, duplicate or escaping bundle member refused.')
        allowed_directory = name in ('app', 'app/helper', 'app/dist', 'app/assets', 'app/assets/roster') or name.startswith(('app/helper/', 'app/dist/'))
        allowed_file = name in REQUIRED or name.startswith(('app/helper/', 'app/dist/'))
        if (member.isdir() and not allowed_directory or member.isfile() and not allowed_file
                or not (member.isdir() or member.isfile()) or member.mode & 0o7000 or member.sparse):
            raise InstallError('Unsupported bundle path/type, symlink, hardlink or special mode.')
        state_name = path.name.lower().removesuffix('.gz')
        if any(part in ('.git', '__pycache__') for part in path.parts) or path.name.startswith('.env') or state_name in ('credentials.json', 'sessions.json', 'session.json', '.htpasswd', '.netrc', 'id_rsa', 'id_ed25519') or path.suffix.lower() in ('.pem', '.key', '.db', '.sqlite', '.sqlite3', '.jsonl', '.pyc', '.log'):
            raise InstallError('Private state, keys or repository metadata cannot be bundled.')
        if member.size < 0 or member.size > 512 * 1024**2:
            raise InstallError('Bundle member exceeds size bound.')
        total += member.size
        if total > MAX_BUNDLE_BYTES or len(members) >= MAX_MEMBERS:
            raise InstallError('Expanded bundle exceeds bound.')
        names.add(name); members.append(member)
    files = {m.name.rstrip('/') for m in members if m.isfile()}
    if not REQUIRED <= files:
        raise InstallError('Bundle is missing the helper, built index or roster catalogue.')
    for name in names:
        if any(parent.as_posix() in files for parent in PurePosixPath(name).parents):
            raise InstallError('Bundle file/directory collision.')
    return members


@contextlib.contextmanager
def verified_bundle(path, expected):
    if not re.fullmatch(r'[0-9a-fA-F]{64}', expected):
        raise InstallError('A SHA256 bundle digest is required.')
    path = Path(path)
    if not path.is_absolute() or path.is_symlink():
        raise InstallError('Bundle must be an absolute regular file path.')
    descriptor = os.open(path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
    with os.fdopen(descriptor, 'rb') as source, tempfile.TemporaryFile() as held:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > MAX_BUNDLE_BYTES:
            raise InstallError('Unexpected bundle file type or compressed size.')
        digest, size = hashlib.sha256(), 0
        while chunk := source.read(1024 * 1024):
            digest.update(chunk); held.write(chunk); size += len(chunk)
            if size > MAX_BUNDLE_BYTES:
                raise InstallError('Compressed bundle exceeds bound.')
        if digest.hexdigest() != expected.lower():
            raise InstallError('Bundle SHA256 mismatch; nothing installed.')
        # Extraction uses this private immutable copy, not a pathname that the
        # uploading user could replace or modify after hash verification.
        held.seek(0)
        try:
            with tarfile.open(fileobj=held, mode='r:*') as archive:
                members = archive_members(archive)
                yield archive, members
        except (tarfile.TarError, EOFError):
            raise InstallError('Invalid or incomplete tar archive.') from None


def extract_app(archive, members, release):
    release = Path(release)
    if release.exists() or release.is_symlink():
        raise InstallError('Extraction target must not exist.')
    release.mkdir(mode=0o700)
    for member in members:
        target = release.joinpath(*PurePosixPath(member.name.rstrip('/')).parts)
        if not target.resolve().is_relative_to(release.resolve()):
            raise InstallError('Extraction escaped its isolated release.')
        if member.isdir():
            target.mkdir(mode=0o700, parents=True, exist_ok=True)
        else:
            target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with archive.extractfile(member) as source, target.open('xb') as destination:
                shutil.copyfileobj(source, destination, 1024 * 1024)
            if target.stat().st_size != member.size:
                raise InstallError('Truncated bundle file.')


def verify_existing_release(archive, members, release, digest):
    if release.is_symlink() or read_regular(release / '.bundle-sha256', 65, root_owned=True) != (digest + '\n').encode():
        raise InstallError('Existing release is not managed by this verified bundle.')
    expected = {m.name.rstrip('/'): m for m in members if m.isfile()}
    observed = {p.relative_to(release).as_posix(): p for p in (release / 'app').rglob('*') if p.is_file() or p.is_symlink()}
    if set(expected) != set(observed):
        raise InstallError('Existing release app files differ; no overwrite permitted.')
    for name, member in expected.items():
        target = observed[name]
        if target.is_symlink() or not stat.S_ISREG(target.stat().st_mode) or target.stat().st_size != member.size:
            raise InstallError('Existing release identity mismatch.')
        with target.open('rb') as old, archive.extractfile(member) as source:
            left, right = hashlib.file_digest(old, 'sha256'), hashlib.file_digest(source, 'sha256')
        if left.digest() != right.digest():
            raise InstallError('Existing release bytes differ; no overwrite permitted.')


def nginx_snippet(access_mode='basic'):
    # The server-owner marker controls these two app locations only. Explicit
    # off overrides any inherited Basic gate; no replacement login is added.
    if access_mode not in ('basic', 'open'):
        raise InstallError('Unknown browser access mode.')
    access = ('    auth_basic off;\n' if access_mode == 'open' else
              '    auth_basic "Private companion";\n    auth_basic_user_file /etc/swgoh-companion/htpasswd;\n')
    common = access + '''    access_log off;
    error_log /dev/null crit;
    add_header Cache-Control "private, no-store" always;
    add_header X-Robots-Tag "noindex, nofollow, noarchive" always;
    proxy_hide_header Cache-Control;
    proxy_hide_header X-Robots-Tag;
    proxy_no_cache 1;
    proxy_cache_bypass 1;
    proxy_buffering off;
    proxy_request_buffering off;
    proxy_set_header Host 127.0.0.1:18865;
    proxy_set_header Authorization "";
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-For "";
    proxy_set_header X-Real-IP "";
    proxy_redirect off;
    client_max_body_size 128m;
    proxy_read_timeout 300s;
    proxy_send_timeout 300s;
    proxy_pass http://127.0.0.1:18865/;
'''
    return ('# ' + MARKER.decode() + 'location = /starwars {\n' + common.replace('proxy_pass http://127.0.0.1:18865/;', 'proxy_pass http://127.0.0.1:18865/__companion_entry;') + '}\n\nlocation ^~ /starwars/ {\n' + common + '}\n').encode()


def patched_site(raw):
    try:
        text = raw.decode('utf-8')
    except UnicodeError:
        raise InstallError('Nginx site is not a supported UTF-8 configuration.') from None
    if re.search(r'\blocation\s+[^\n{;]*starwars', re.sub(r'#[^\r\n]*', '', text), re.IGNORECASE):
        raise InstallError('An existing private route is not owned by this installer.')
    lines = text.splitlines(keepends=True)
    anchors = [i for i, line in enumerate(lines) if re.fullmatch(r'\s*include\s+[^;\s#]*simcity[^;\s#]*;\s*(?:#[^\r\n]*)?\r?\n?', line, re.IGNORECASE)]
    if len(anchors) != 1:
        raise InstallError('Select one site containing exactly one SimCity snippet include.')
    # The include must be directly in a server block, not an HTTP/location/map
    # context. Tokenize only the prefix, ignoring quoted strings and comments.
    prefix = ''.join(lines[:anchors[0]])
    tokens = re.findall(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|#[^\r\n]*|[{};]|[^\s{};]+', prefix)
    stack, statement = [], []
    for token in tokens:
        if token.startswith('#'):
            continue
        if token == '{':
            stack.append(statement[0] if statement else ''); statement = []
        elif token == '}':
            if not stack:
                raise InstallError('Unbalanced Nginx site.')
            stack.pop(); statement = []
        elif token == ';':
            statement = []
        else:
            statement.append(token)
    if not stack or stack[-1] != 'server':
        raise InstallError('SimCity include is not directly inside a server block.')
    include = f'include {SNIPPET.as_posix()};'
    existing = [i for i, line in enumerate(lines) if SNIPPET.as_posix() in line and not line.lstrip().startswith('#')]
    if existing:
        if existing != [anchors[0] + 1] or lines[existing[0]].strip() != include:
            raise InstallError('Unexpected existing private-route include; no site overwrite.')
        return raw
    indentation = re.match(r'\s*', lines[anchors[0]]).group().replace('\r', '').replace('\n', '')
    newline = '\r\n' if lines[anchors[0]].endswith('\r\n') else '\n'
    if not lines[anchors[0]].endswith('\n'):
        raise InstallError('SimCity include must have a complete line boundary.')
    lines.insert(anchors[0] + 1, indentation + include + newline)
    return ''.join(lines).encode('utf-8')


def checked(command, *, capture=False):
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
    if result.returncode:
        # Do not echo external command output, environment or configuration.
        raise InstallError('Required installer command failed: ' + Path(command[0]).name)
    return result.stdout if capture else None


def managed_root(path, owners=(0,)):
    if path.exists() or path.is_symlink():
        if path.is_symlink() or not path.is_dir() or path.stat().st_uid not in owners or path.stat().st_mode & 0o022 or read_regular(path / '.managed-by', 100, root_owned=True) != MARKER:
            raise InstallError('Existing deployment directory has unexpected ownership.')


def safe_directory(path, *, owner=0):
    if path.is_symlink() or path.exists() and (not path.is_dir() or path.stat().st_uid != owner or path.stat().st_mode & 0o022):
        raise InstallError('Unexpected deployment subdirectory ownership or symlink.')


def prepare_release_parent(path, gid):
    # The installer deliberately uses umask077. mkdir's requested0750 alone
    # therefore becomes0700 and would prevent the service group traversing
    # this parent even when every release below it has correct permissions.
    path.mkdir(mode=0o750, exist_ok=True)
    os.chown(path, 0, gid)
    os.chmod(path, 0o750)


def atomic_write(path, data, mode=0o600, uid=0, gid=0):
    if path.is_symlink():
        raise InstallError('Symlink configuration refused.')
    temporary = path.with_name('.' + path.name + '.install-' + secrets.token_hex(8))
    try:
        with temporary.open('xb') as stream:
            os.chmod(temporary, mode); os.chown(temporary, uid, gid)
            stream.write(data); stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, path)
        descriptor = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
    finally:
        if temporary.exists():
            temporary.unlink()


def create_managed_root(path, gid=0, uid=0, mode=0o750):
    if not path.exists():
        path.mkdir(mode=0o750, parents=True)
        atomic_write(path / '.managed-by', MARKER, mode=0o640)
    os.chown(path, uid, gid); os.chmod(path, mode)


KEY_PROGRAM = r'''
import os, secrets, stat, sys
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
directory, uid, gid = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
def retain(name, produce, verify):
    path = directory / name
    if path.is_symlink(): raise RuntimeError('Key symlink refused')
    if path.exists():
        info = path.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != uid or stat.S_IMODE(info.st_mode) not in (0o400, 0o600) or info.st_size > 32768: raise RuntimeError('Unexpected key ownership or mode')
        verify(path.read_bytes()); return
    data = produce(); verify(data)
    temporary = directory / ('.key-' + secrets.token_hex(12))
    try:
        with temporary.open('xb') as handle:
            os.chmod(temporary, 0o600); os.chown(temporary, uid, gid)
            handle.write(data); handle.flush(); os.fsync(handle.fileno())
        os.link(temporary, path)  # Atomic creation; never replace an existing key.
    finally:
        if temporary.exists(): temporary.unlink()
def check_rsa(raw):
    key = serialization.load_pem_private_key(raw, password=None)
    if not isinstance(key, rsa.RSAPrivateKey) or key.key_size != 3072 or key.public_key().public_numbers().e != 65537: raise RuntimeError('Unexpected migration key')
def check_session(raw):
    if len(raw) != 32: raise RuntimeError('Unexpected session key length')
retain('migration-private.pem', lambda: rsa.generate_private_key(public_exponent=65537, key_size=3072).private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()), check_rsa)
retain('sessions.key', lambda: secrets.token_bytes(32), check_session)
descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
try: os.fsync(descriptor)
finally: os.close(descriptor)
'''


def environment(origin):
    origin = origin_value(origin)
    values = {
        'SWGOH_SERVER_MODE': '1', 'SWGOH_PUBLIC_ORIGIN': origin, 'SWGOH_PORT': '18865',
        'SWGOH_PRIVATE_DATA_DIR': (DATA / 'state').as_posix(),
        'SWGOH_SESSION_KEY_FILE': (DATA / 'keys/sessions.key').as_posix(),
        'SWGOH_MIGRATION_KEY_FILE': (DATA / 'keys/migration-private.pem').as_posix(),
        'SWGOH_AUTOMATION_ENABLED': '0',
    }
    return ''.join(f'{key}={value}\n' for key, value in values.items()).encode()


def discover_site():
    configured = os.environ.get('NGINX_SITE')
    if configured:
        path = Path(configured)
        if not path.is_absolute():
            raise InstallError('NGINX_SITE must be an absolute existing site path.')
        candidates = [path.resolve(strict=True)]
    else:
        directory = Path('/etc/nginx/sites-enabled')
        entries = list(directory.iterdir()) if directory.is_dir() else []
        if len(entries) > 64:
            raise InstallError('Set NGINX_SITE explicitly for this Nginx installation.')
        candidates = []
        for entry in entries:
            target = entry.resolve(strict=True)
            raw = read_regular(target, 1024 * 1024, root_owned=True)
            if re.search(rb'(?im)^\s*include\s+[^;\s#]*simcity[^;\s#]*;', raw):
                candidates.append(target)
    if len(set(candidates)) != 1:
        raise InstallError('Set NGINX_SITE to the single existing SimCity snippet site.')
    site = candidates[0]
    if not site.is_relative_to(Path('/etc/nginx')):
        raise InstallError('Nginx site must remain under /etc/nginx.')
    raw = read_regular(site, 1024 * 1024, root_owned=True)
    return site, raw, patched_site(raw)


def nginx_preflight(site):
    import grp, pwd
    configuration = checked(['nginx', '-T'], capture=True).decode('utf-8')
    sections = re.split(r'(?m)^# configuration file ([^\r\n]+):\s*\n', configuration)
    for index in range(1, len(sections), 2):
        name, body = sections[index:index + 2]
        if Path(name).resolve() == SNIPPET.resolve():
            if body.strip() not in {nginx_snippet(mode).decode().strip() for mode in ('basic', 'open')}:
                raise InstallError('Unexpected existing private Nginx snippet.')
            continue
        uncommented = re.sub(r'#[^\r\n]*', '', body)
        if re.search(r'\blocation\s+[^\n{;]*starwars', uncommented, re.IGNORECASE):
            raise InstallError('An existing private route is not owned by this installer.')
    includes = re.findall(r'(?m)^\s*include\s+' + re.escape(SNIPPET.as_posix()) + r'\s*;', configuration)
    if len(includes) > 1:
        raise InstallError('Private snippet is included by more than one site.')
    users = re.findall(r'(?m)^\s*user\s+([A-Za-z0-9_-]+)(?:\s+([A-Za-z0-9_-]+))?\s*;', configuration)
    if len(users) != 1:
        raise InstallError('Cannot establish the configured Nginx worker identity.')
    username, groupname = users[0]
    worker = pwd.getpwnam(username)
    return grp.getgrnam(groupname).gr_gid if groupname else worker.pw_gid


def service_identity():
    import pwd, grp
    try:
        user = pwd.getpwnam('swgoh-companion')
    except KeyError:
        try:
            grp.getgrnam('swgoh-companion')
        except KeyError:
            return None
        raise InstallError('Unexpected pre-existing service group.') from None
    if user.pw_uid == 0 or user.pw_dir != str(DATA) or user.pw_shell not in ('/usr/sbin/nologin', '/sbin/nologin') or grp.getgrgid(user.pw_gid).gr_name != 'swgoh-companion':
        raise InstallError('Unexpected pre-existing service user ownership.')
    return user


def secure_release(release, gid):
    for path in (release, *release.rglob('*')):
        if path.is_symlink():
            if not path.resolve().is_relative_to(release / 'venv'):
                raise InstallError('Unexpected release symlink.')
            os.chown(path, 0, gid, follow_symlinks=False)
            continue
        info = path.stat()
        os.chown(path, 0, gid)
        os.chmod(path, 0o750 if path.is_dir() or info.st_mode & 0o111 else 0o640)


def main(arguments):
    if sys.platform != 'linux' or sys.version_info < (3, 12) or os.geteuid() != 0:
        raise InstallError('A root Linux shell with Python 3.12 or newer is required.')
    if len(arguments) != 5:
        raise InstallError('Invalid installer arguments.')
    bundle, digest, raw_origin, basic_file, script_directory = arguments
    origin = origin_value(raw_origin); digest = digest.lower()
    source = Path(script_directory)
    unit = read_regular(source / SERVICE, 16384)
    requirements = read_regular(source / 'requirements.txt', 1024)
    if not unit.startswith(b'# ' + MARKER) or requirements.strip() != b'cryptography==50.0.2':
        raise InstallError('Unexpected installer service or dependency template.')
    for command in ('nginx', 'systemctl', 'useradd', 'flock'):
        if not shutil.which(command):
            raise InstallError('Install the documented server prerequisites first.')
    version = checked(['systemctl', '--version'], capture=True).decode('ascii', errors='replace')
    match = re.match(r'systemd ([0-9]+)', version)
    if not match or int(match[1]) < 249:
        raise InstallError('systemd249 or newer is required for the declared socket-bind sandbox.')
    # Serialize installers without creating files in another application's tree.
    import fcntl
    descriptor = os.open('/run/lock/swgoh-companion-install.lock', os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, 'r+b') as install_lock:
        info = os.fstat(install_lock.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != 0:
            raise InstallError('Unexpected installer lock ownership.')
        os.fchmod(install_lock.fileno(), 0o600)
        fcntl.flock(install_lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return install_locked(bundle, digest, origin, basic_file, source, unit, requirements)


def probe_service_port(address=('127.0.0.1', 18865)):
    # A safely stopped HTTP server can leave accepted sockets in TIME_WAIT.
    # Linux SO_REUSEADDR permits that normal restart, but bind+listen still
    # refuses an actual live listener. Never use SO_REUSEPORT here.
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(address)
            probe.listen(1)
        except OSError:
            raise InstallError('Loopback service port is already owned; nothing changed.') from None


def install_locked(bundle, digest, origin, basic_file, source, unit, requirements):
    access_mode = browser_access_mode()
    auth = basic_records(basic_file) if access_mode == 'basic' else None
    user = service_identity()
    for path in (BASE, CONFIG):
        managed_root(path)
    managed_root(DATA, owners=(0, user.pw_uid) if user else (0,))
    if UNIT.exists() or UNIT.is_symlink():
        if read_regular(UNIT, 16384, root_owned=True) != unit:
            raise InstallError('Existing service unit has unexpected ownership/content.')
    fragment = checked(['systemctl', 'show', '--property=FragmentPath', '--value', SERVICE], capture=True).decode().strip()
    dropins = checked(['systemctl', 'show', '--property=DropInPaths', '--value', SERVICE], capture=True).decode().strip()
    if fragment and Path(fragment).resolve() != UNIT or dropins:
        raise InstallError('Unexpected service fragment or drop-in ownership.')
    if checked_status(['systemctl', 'is-active', '--quiet', SERVICE]) == 0:
        raise InstallError('Existing companion is active; arrange a safe idle stop first.')
    probe_service_port()
    for path in (BASE / 'releases', CONFIG / 'backups', UNIT.parent, SNIPPET.parent):
        safe_directory(path)
    site, old_site, new_site = discover_site()
    nginx_gid = nginx_preflight(site)
    if SNIPPET.exists() or SNIPPET.is_symlink():
        if read_regular(SNIPPET, 16384, root_owned=True) not in {nginx_snippet(mode) for mode in ('basic', 'open')}:
            raise InstallError('Unexpected existing private Nginx snippet ownership/content.')
    current = BASE / 'current'
    old_current = None
    if current.exists() or current.is_symlink():
        if not current.is_symlink() or current.lstat().st_uid != 0:
            raise InstallError('Unexpected current-release ownership.')
        old_current = os.readlink(current)
        target = current.resolve(strict=True)
        if target.parent != BASE / 'releases' or not re.fullmatch(r'[0-9a-f]{64}', target.name):
            raise InstallError('Current release escapes the managed release directory.')
    was_enabled = checked_status(['systemctl', 'is-enabled', '--quiet', SERVICE]) == 0
    with verified_bundle(bundle, digest) as (archive, members):
        if user is None:
            checked(['useradd', '--system', '--user-group', '--home-dir', str(DATA), '--no-create-home', '--shell', '/usr/sbin/nologin', 'swgoh-companion'])
            user = service_identity()
        create_managed_root(BASE)
        create_managed_root(DATA, user.pw_gid, user.pw_uid, mode=0o700)
        create_managed_root(CONFIG, nginx_gid)
        if not SNIPPET.parent.exists():
            SNIPPET.parent.mkdir(mode=0o755)
        releases = BASE / 'releases'; prepare_release_parent(releases, user.pw_gid)
        for name in ('state', 'keys'):
            directory = DATA / name
            if directory.is_symlink():
                raise InstallError('Private storage symlink refused.')
            directory.mkdir(mode=0o700, exist_ok=True)
            if directory.stat().st_uid not in (0, user.pw_uid):
                raise InstallError('Unexpected private storage ownership.')
            os.chown(directory, user.pw_uid, user.pw_gid); os.chmod(directory, 0o700)
        release = releases / digest
        if release.exists() or release.is_symlink():
            verify_existing_release(archive, members, release, digest)
        else:
            # A new content-addressed release is isolated until current changes.
            extract_app(archive, members, release)
            atomic_write(release / '.bundle-sha256', (digest + '\n').encode())
        python = release / 'venv/bin/python'
        if not python.exists():
            checked([sys.executable, '-m', 'venv', '--copies', str(release / 'venv')])
            atomic_write(release / 'requirements.txt', requirements)
            checked([str(python), '-m', 'pip', 'install', '--disable-pip-version-check', '--no-cache-dir', '--only-binary=:all:', '-r', str(release / 'requirements.txt')])
        checked([str(python), '-I', '-c', 'import cryptography; assert cryptography.__version__ == "50.0.2"'])
        checked([str(python), '-I', '-c', KEY_PROGRAM, str(DATA / 'keys'), str(user.pw_uid), str(user.pw_gid)])
        secure_release(release, user.pw_gid)
        os.chown(BASE, 0, user.pw_gid)
        backups = CONFIG / 'backups'; backups.mkdir(mode=0o700, exist_ok=True)
        backup = backups / (time.strftime('%Y%m%dT%H%M%SZ', time.gmtime()) + '-' + secrets.token_hex(5))
        backup.mkdir(mode=0o700)
        if read_regular(site, 1024 * 1024, root_owned=True) != old_site:
            raise InstallError('Nginx site changed during preparation; no site overwrite.')
        if browser_access_mode() != access_mode:
            raise InstallError('Browser access marker changed during preparation; nothing reconfigured.')
        changes = [(UNIT, unit, 0o644, 0), (CONFIG / 'service.env', environment(origin), 0o600, 0),
                   (SNIPPET, nginx_snippet(access_mode), 0o644, 0),
                   (site, new_site, stat.S_IMODE(site.stat().st_mode), site.stat().st_gid)]
        if auth is not None:
            changes.insert(2, (CONFIG / 'htpasswd', auth, 0o640, nginx_gid))
        previous = []
        for index, (path, data, mode, gid) in enumerate(changes):
            if path.exists() or path.is_symlink():
                old = read_regular(path, 1024 * 1024, root_owned=True); info = path.stat()
                atomic_write(backup / f'{index}.backup', old)
                previous.append((path, old, stat.S_IMODE(info.st_mode), info.st_uid, info.st_gid))
            else:
                previous.append((path, None, None, None, None))
        manifest = [dict(path=str(path), backup=f'{index}.backup' if old is not None else None, mode=mode, uid=uid, gid=gid) for index, (path, old, mode, uid, gid) in enumerate(previous)]
        atomic_write(backup / 'manifest.json', json.dumps(dict(files=manifest, oldCurrent=old_current, digest=digest)).encode())
        started, changed_current = False, False
        try:
            for path, data, mode, gid in changes:
                atomic_write(path, data, mode=mode, gid=gid)
            checked(['nginx', '-t'])  # No reload before the new include validates.
            temporary = BASE / ('.current-' + secrets.token_hex(8))
            temporary.symlink_to(release)
            os.replace(temporary, current); changed_current = True
            checked(['systemctl', 'daemon-reload'])
            started = True
            checked(['systemctl', 'start', SERVICE])
            for attempt in range(20):
                if checked_status(['systemctl', 'is-active', '--quiet', SERVICE]) == 0:
                    try:
                        with socket.create_connection(('127.0.0.1', 18865), timeout=0.25):
                            break
                    except OSError:
                        pass
                time.sleep(0.25)
            else:
                raise InstallError('Companion did not become ready on its loopback port.')
            checked(['systemctl', 'enable', SERVICE])
            checked(['systemctl', 'reload', 'nginx'])
        except BaseException:
            rollback_failed = False
            if started:
                rollback_failed |= checked_status(['systemctl', 'stop', SERVICE]) != 0
            for path, old, mode, uid, gid in reversed(previous):
                try:
                    if old is None:
                        if path.exists(): path.unlink()
                    else:
                        atomic_write(path, old, mode, uid, gid)
                except (OSError, InstallError):
                    rollback_failed = True
            if changed_current:
                try:
                    if old_current is None:
                        current.unlink()
                    else:
                        temporary = BASE / ('.rollback-' + secrets.token_hex(8))
                        temporary.symlink_to(old_current); os.replace(temporary, current)
                except OSError:
                    rollback_failed = True
            if not was_enabled:
                checked_status(['systemctl', 'disable', SERVICE])
            checked_status(['systemctl', 'daemon-reload'])
            if checked_status(['nginx', '-t']) == 0:
                rollback_failed |= checked_status(['systemctl', 'reload', 'nginx']) != 0
            else:
                rollback_failed = True
            if rollback_failed:
                raise InstallError('Installation failed and rollback needs operator review; private backups and keys retained.') from None
            raise
    print('Private companion installed read-only. Account handoff and automation remain disabled.')
    return 0


def checked_status(command):
    return subprocess.run(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False).returncode


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (InstallError, OSError, ValueError, KeyError) as failure:
        print('Private installation stopped: ' + (str(failure) if isinstance(failure, InstallError) else 'system prerequisite or filesystem operation failed; retained releases/keys were not deleted.'), file=sys.stderr)
        sys.exit(1)
PY_INSTALLER
