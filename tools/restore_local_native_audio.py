"""Restore six ignored local audio files from a validated, same-repository worktree."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
UI_CUES = {
    'energy-refill.wav': ('PLAY_UI_PLAYERHUDCONTROLLER_ENERGY_REFRESH_SUCCESS', 513112808),
    'menu-open.wav': ('PLAY_UI_OPEN', 484093821),
    'menu-close.wav': ('PLAY_UI_CLOSE', 220236269),
}
STATE_EVENT = {'name': 'SET_GS_HOME_BASE', 'id': 3554964874,
               'group': 804877345, 'state': 1517901844}
CHANNEL_EVENTS = {'music': 935928438, 'ambience': 3554964874}


class AudioUnavailable(ValueError):
    pass


def _directory(path):
    # This repair never uses a network share, URL, or Git remote.
    if str(path).startswith(('\\\\', '//')) or '://' in str(path):
        raise AudioUnavailable('Audio directory must be local')
    return Path(path).resolve()


def _read(directory, name, limit=64 * 1024 * 1024):
    path = directory / name
    if path.is_symlink() or path.resolve().parent != directory or not path.is_file():
        raise AudioUnavailable('Missing or unsafe audio file')
    if not 0 < path.stat().st_size <= limit:
        raise AudioUnavailable('Invalid audio file size')
    return path.read_bytes()


def _json(raw):
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise AudioUnavailable('Invalid audio metadata') from exc
    if not isinstance(value, dict):
        raise AudioUnavailable('Invalid audio metadata')
    return value


def _digest(value):
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value):
        raise AudioUnavailable('Invalid audio SHA256')
    return value


def cue_hashes(root):
    metadata = _json(_read(root / 'assets' / 'audio', 'native-cues.json', 65536))
    rows = metadata.get('events')
    if not isinstance(rows, list) or len(rows) != len(UI_CUES):
        raise AudioUnavailable('Expected three native UI cues')
    hashes = {}
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get('file'), str) or row['file'] not in UI_CUES:
            raise AudioUnavailable('Unexpected native UI cue')
        name = row['file']
        if name in hashes or (row.get('event'), row.get('mediaId')) != UI_CUES[name]:
            raise AudioUnavailable('Wrong native UI event')
        hashes[name] = _digest(row.get('sha256'))
    return hashes


def validated_files(directory, hashes):
    """Read and validate the entire set before any destination writes."""
    directory = _directory(directory)
    raw = _read(directory, 'manifest.json', 65536)
    manifest = _json(raw)
    if type(manifest.get('version')) is not int or manifest['version'] != 1 or manifest.get('localOnly') is not True:
        raise AudioUnavailable('Expected version 1 local-only audio')
    state = manifest.get('stateEvent')
    if not isinstance(state, dict) or any(type(state.get(k)) is not type(v) or state[k] != v
                                          for k, v in STATE_EVENT.items()):
        raise AudioUnavailable('Wrong native Home Base state')
    channels = manifest.get('channels')
    if not isinstance(channels, dict):
        raise AudioUnavailable('Missing native audio channels')
    expected = dict(hashes)
    for kind, event in CHANNEL_EVENTS.items():
        row = channels.get(kind)
        if not isinstance(row, dict) or type(row.get('eventId')) is not int or row['eventId'] != event:
            raise AudioUnavailable('Wrong native channel event')
        name = row.get('url')
        if not isinstance(name, str) or not re.fullmatch('[a-z0-9-]+[.]ogg', name) or name in expected:
            raise AudioUnavailable('Unsafe or duplicate native channel filename')
        expected[name] = _digest(row.get('sha256'))
    files = {}
    for name, digest in expected.items():
        payload = _read(directory, name)
        if hashlib.sha256(payload).hexdigest() != digest:
            raise AudioUnavailable('Native audio checksum mismatch')
        files[name] = payload
    files['manifest.json'] = raw
    return files


def worktree_sources(root):
    """Git's own worktree registry limits discovery to this repository."""
    result = subprocess.run(
        ['git', '-C', str(root), 'worktree', 'list', '--porcelain', '-z'],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        timeout=5, check=True,
    )
    for field in os.fsdecode(result.stdout).split('\0'):
        if field.startswith('worktree '):
            candidate = _directory(field[len('worktree '):])
            if candidate != root:
                yield candidate / 'dist' / 'local-native-audio'


def _publish(destination, files):
    destination.mkdir(parents=True, exist_ok=True)
    changed = {}
    previous = {}
    for name, payload in files.items():
        target = destination / name
        if target.is_symlink() or target.resolve().parent != destination or (target.exists() and not target.is_file()):
            raise AudioUnavailable('Unsafe audio destination file')
        old = target.read_bytes() if target.exists() else None
        if old != payload:
            changed[name] = payload
            previous[name] = old
    if not changed:
        return
    # Stage all bytes first. Publish the validated manifest only after the media.
    # Keep previous bytes for rollback if a replacement fails midway.
    changed['manifest.json'] = files['manifest.json']
    if 'manifest.json' not in previous:
        previous['manifest.json'] = (destination / 'manifest.json').read_bytes()
    published = []
    with tempfile.TemporaryDirectory(prefix='.native-audio-', dir=destination) as temporary:
        staging = Path(temporary)
        for name, payload in changed.items():
            (staging / name).write_bytes(payload)
        try:
            for name in [n for n in changed if n != 'manifest.json'] + ['manifest.json']:
                os.replace(staging / name, destination / name)
                published.append(name)
        except OSError:
            for name in reversed(published):
                if previous[name] is None:
                    (destination / name).unlink()
                else:
                    (staging / name).write_bytes(previous[name])
                    os.replace(staging / name, destination / name)
            raise


def restore(root=ROOT, source=None):
    root = _directory(root)
    # The local launcher deliberately serves dist through an in-repository
    # junction to its staged build. Follow that owned directory, while keeping
    # both the served root and audio destination inside this checkout.
    served_root = (root / 'dist').resolve()
    if not served_root.is_relative_to(root):
        raise AudioUnavailable('Unsafe served directory')
    destination = served_root / 'local-native-audio'
    if destination.resolve() != destination:
        raise AudioUnavailable('Unsafe audio destination directory')
    hashes = cue_hashes(root)
    try:
        validated_files(destination, hashes)
        return 'already valid'
    except (OSError, AudioUnavailable):
        pass
    sources = [_directory(source)] if source is not None else worktree_sources(root)
    for candidate in sources:
        if candidate == destination:
            continue
        try:
            files = validated_files(candidate, hashes)
        except (OSError, AudioUnavailable):
            continue
        _publish(destination, files)
        return 'restored'
    raise AudioUnavailable('No complete validated local audio source found')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, help='Explicit local directory containing the five media files and manifest.json')
    args = parser.parse_args(argv)
    try:
        print('Local native audio: ' + restore(source=args.source))
        return 0
    except (OSError, ValueError, subprocess.SubprocessError):
        # One bounded warning; never print file contents, credentials, or Git output.
        print('Warning: local native audio unavailable; companion can continue without it.', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
