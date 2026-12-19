"""Freeze new commands and stop only an idle private companion.

Administrative deployment utility. It neither connects an account nor sends a
game request. Callers retain the maintenance flag until their update is checked.
"""
import os
from pathlib import Path
import stat
import tempfile
import json
import time


class ActiveServiceError(RuntimeError):
    pass


def require_idle(status, expected_accounts=None):
    if not isinstance(status, dict) or status.get('busy') is not False or status.get('connected') is not False:
        raise ActiveServiceError('The companion must be idle and disconnected before an update.')
    for key in ('multiRun', 'linkStatus', 'operationProgress'):
        value = status.get(key)
        if value is not None and (not isinstance(value, dict) or value.get('running')):
            raise ActiveServiceError('A companion operation is still running.')
    commands = (status.get('liveControls') or {}).get('commands', [])
    if not isinstance(commands, list) or any(not isinstance(row, dict) or row.get('status') in ('queued', 'running') for row in commands):
        raise ActiveServiceError('Live commands must finish before an update.')
    accounts = status.get('savedAccounts')
    if not isinstance(accounts, list) or expected_accounts is not None and len(accounts) != expected_accounts:
        raise ActiveServiceError('The saved account inventory changed; no service was stopped.')


def established_connections(text, port):
    """Count server-side IPv4 handlers; TIME_WAIT is deliberately excluded."""
    count = 0
    for line in text.splitlines()[1:]:
        columns = line.split()
        if len(columns) < 4:
            raise ActiveServiceError('Cannot validate the helper connection table.')
        try:
            local_port = int(columns[1].rsplit(':', 1)[1], 16)
            state = int(columns[3], 16)
        except (ValueError, IndexError):
            raise ActiveServiceError('Cannot validate the helper connection table.') from None
        count += local_port == port and state == 1
    return count


def _previous(flag):
    if flag.is_symlink():
        raise ActiveServiceError('Unexpected maintenance flag type.')
    try:
        with flag.open('rb') as source:
            info = os.fstat(source.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 16384:
                raise ActiveServiceError('Unexpected maintenance flag type or size.')
            return source.read(16385)
    except FileNotFoundError:
        return None


def write_flag(data, raw):
    """Atomic, service-owned flag: root:root 0600 would bypass its reader."""
    data = Path(data)
    if data.is_symlink() or not data.is_dir():
        raise ActiveServiceError('Expected the existing private state directory.')
    owner = data.stat()
    descriptor, name = tempfile.mkstemp(prefix='.idle-update-', dir=data)
    temporary = Path(name)
    try:
        os.chmod(temporary, 0o600)
        if hasattr(os, 'fchown'):
            os.fchown(descriptor, owner.st_uid, owner.st_gid)
        with os.fdopen(descriptor, 'wb') as output:
            descriptor = None
            output.write(raw)
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, data / 'maintenance.json')
    finally:
        if descriptor is not None:
            os.close(descriptor)
        temporary.unlink(missing_ok=True)


def restore_flag(data, previous):
    if previous is None:
        (Path(data) / 'maintenance.json').unlink(missing_ok=True)
    else:
        write_flag(data, previous)


def freeze_and_stop(data, fetch_status, wait_for_quiet, stop_service, *, expected_accounts=None):
    """Drain handlers that passed the old gate, recheck, then stop this service.

    On rejection/exception the original flag is restored. On success the caller
    owns the frozen service and must preserve/restore the returned old flag.
    """
    data = Path(data)
    initial = fetch_status()
    require_idle(initial, expected_accounts)
    if (initial.get('maintenance') or {}).get('requested'):
        raise ActiveServiceError('Another maintenance handoff is already active.')
    previous = _previous(data / 'maintenance.json')
    try:
        write_flag(data, json.dumps({'requested': True, 'requestedAt': time.time(), 'reason': 'Installing a verified private companion update'}).encode('utf-8'))
        frozen = fetch_status()
        if (frozen.get('maintenance') or {}).get('requested') is not True:
            raise ActiveServiceError('The helper did not observe maintenance; no service was stopped.')
        if not wait_for_quiet():
            raise ActiveServiceError('Existing helper requests did not drain; no service was stopped.')
        require_idle(fetch_status(), expected_accounts)
        stop_service()
        return previous
    except BaseException:
        restore_flag(data, previous)
        raise
