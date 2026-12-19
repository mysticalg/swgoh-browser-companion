"""Daily reset metadata from the held native per-account challenge reset.

No RPC, local-midnight/reset-hour fallback, refresh, account switch or timer.
The caller owns synchronization when attaching metadata to shared profiles.
"""
import math
import re

from protocol import decode

MAX_ACTIVE_SECONDS = 48 * 60 * 60
MAX_QUEST_RECORDS = 8192
SOURCE = 'native-daily-challenge-expiry'
RESET_SOURCE = 'native-challenge-reset-time'
FIELDS = ('dailyResetAt', 'dailyResetVerified', 'dailyResetSource', 'dailyResetQuestIds', 'dailyResetReason')


def _unknown(reason):
    return dict(dailyResetAt=None, dailyResetVerified=False, dailyResetSource='unknown',
                dailyResetQuestIds=[], dailyResetReason=reason)


def _first(message, field):
    values = message.get(field) if isinstance(message, dict) else None
    return values[0] if isinstance(values, (list, tuple)) and values else None


def _message(raw):
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, (bytes, bytearray)) or len(raw) > 2 * 1024**2:
        return {}
    try:
        return decode(bytes(raw))
    except (ValueError, TypeError, OverflowError):
        return {}


def _seconds(value):
    if type(value) not in (int, float) or not 0 < value <= 2**53 - 1 or not math.isfinite(value):
        return None
    value = value / 1000 if value > 10**12 else value
    return int(value) if value == int(value) else value


def _code(value):
    if type(value) is int:
        value = str(value)
    if not isinstance(value, str):
        return None
    value = value.replace('-', '')
    return value if re.fullmatch(r'[0-9]{9}', value) else None


def _native_account(initial):
    return _code(_first(_message(_first(initial, 2)), 19))


def _challenges(catalogue):
    if catalogue is None:
        # Reuse the already-held native activity catalogue. Importing this data
        # module does not issue game requests or perform an account action.
        try:
            from activities import DATA
            catalogue = DATA
        except (ImportError, OSError, ValueError):
            return None
    if not isinstance(catalogue, dict):
        return None
    result = catalogue.get('challenges') if 'challenges' in catalogue else catalogue
    return result if isinstance(result, dict) else None


def daily_reset_metadata(initial, now, catalogue=None):
    """Return the native initial22 boundary, or known Daily expiries if absent.

    `now` is the corresponding confirmed server time. Both native seconds and
    millisecond epochs are accepted. A valid expiry must be strictly future and
    at most48 hours from that observation. Claimed daily records still provide
    the daily window boundary. Episode/event/unknown catalogue types never do.
    """
    now = _seconds(now)
    if now is None:
        return _unknown('missing-server-time')
    if not isinstance(initial, dict):
        return _unknown('missing-native-initial')
    # InitialDataResponse.ChallengeResetTime is field22 in the original schema.
    # It remains available after daily challenge records have been claimed or
    # removed; Episode/event expiration fields are unrelated to this boundary.
    reset = _seconds(_first(initial, 22))
    if reset is not None and now < reset <= now + MAX_ACTIVE_SECONDS:
        return dict(dailyResetAt=reset, dailyResetVerified=True, dailyResetSource=RESET_SOURCE,
                    dailyResetQuestIds=[], dailyResetReason=None)
    challenges = _challenges(catalogue)
    if challenges is None:
        return _unknown('daily-catalogue-unavailable')
    records = initial.get(21, [])
    if not isinstance(records, (list, tuple)):
        return _unknown('malformed-native-challenge-list')
    if len(records) > MAX_QUEST_RECORDS:
        return _unknown('native-challenge-list-exceeds-bound')
    candidates = {}
    for raw in records:
        record = _message(raw)
        raw_id = _first(record, 1)
        if not isinstance(raw_id, bytes) or len(raw_id) > 240:
            continue
        try:
            quest_id = raw_id.decode('utf-8')
        except UnicodeError:
            continue
        if not re.fullmatch(r'[A-Za-z0-9_.:\-]{1,240}', quest_id):
            continue
        definition = challenges.get(quest_id)
        if not isinstance(definition, dict) or type(definition.get('type')) is not int or definition['type'] != 1:
            continue
        expiry = _seconds(_first(record, 5))
        if expiry is not None and now < expiry <= now + MAX_ACTIVE_SECONDS:
            candidates.setdefault(expiry, set()).add(quest_id)
    if not candidates:
        return _unknown('no-active-native-daily-expiry')
    earliest = min(candidates)
    return dict(dailyResetAt=earliest, dailyResetVerified=True, dailyResetSource=SOURCE,
                dailyResetQuestIds=sorted(candidates[earliest]), dailyResetReason=None)


def _for_profile(initial, profile, catalogue):
    expected, observed = _code(profile.get('allyCode')), _native_account(initial)
    if expected is None or observed is None:
        return _unknown('account-identity-unavailable')
    if expected != observed:
        return _unknown('account-identity-mismatch')
    return daily_reset_metadata(initial, profile.get('serverTime'), catalogue)


def _apply(profile, metadata):
    # Do not share a mutable diagnostics list between current/rendered caches.
    profile.update({key: list(value) if isinstance(value, list) else value for key, value in metadata.items()})
    return profile


def attach(initial, profile, catalogue=None):
    """Replace all old reset/verification fields after native account matching.

    Mutates/returns only the supplied profile. An old guessed timestamp or even
    a pre-existing verified flag is never promoted without native evidence.
    """
    if not isinstance(profile, dict):
        raise ValueError('An existing public profile dictionary is required')
    return _apply(profile, _for_profile(initial, profile, catalogue))


def _same_snapshot(profile, other):
    return (_code(profile.get('allyCode')) == _code(other.get('allyCode'))
            and profile.get('snapshotRevision') == other.get('snapshotRevision'))


def reconcile_cached(state, catalogue=None):
    """Patch reset fields in held inspection/current profiles, without refresh.

    Caller holds its existing state lock. Cached native initial/profile must
    agree with the account key. Rendered/current profiles also need matching
    snapshot identity; mismatched records receive unknown metadata. No native
    initial, revision, balance, selection, session or runner field is changed.
    """
    if not isinstance(state, dict):
        raise ValueError('An existing state dictionary is required')
    cache = state.get('_accountInspection')
    cache = cache if isinstance(cache, dict) else {}
    sources, patched = {}, set()
    totals = dict(profiles=0, verified=0, unknown=0)

    def apply(profile, metadata):
        if id(profile) in patched:
            return
        patched.add(id(profile)); _apply(profile, metadata)
        totals['profiles'] += 1
        totals['verified' if metadata['dailyResetVerified'] else 'unknown'] += 1

    for key, record in cache.items():
        if not isinstance(record, dict) or not isinstance(record.get('profile'), dict):
            continue
        profile = record['profile']; code = _code(key)
        if code is None or code != _code(profile.get('allyCode')):
            metadata = _unknown('cached-account-identity-mismatch')
        else:
            metadata = _for_profile(record.get('initial'), profile, catalogue)
            sources[code] = (profile, record.get('initial'))
        apply(profile, metadata)
        rendered = record.get('rendered')
        if isinstance(rendered, dict):
            rendered_metadata = (_for_profile(record.get('initial'), rendered, catalogue)
                                 if code == _code(profile.get('allyCode')) and _same_snapshot(profile, rendered)
                                 else _unknown('cached-snapshot-identity-mismatch'))
            apply(rendered, rendered_metadata)
    current = state.get('profile')
    if isinstance(current, dict):
        source = sources.get(_code(current.get('allyCode')))
        metadata = (_for_profile(source[1], current, catalogue)
                    if source and _same_snapshot(source[0], current)
                    else _unknown('cached-native-snapshot-unavailable'))
        apply(current, metadata)
    for rows in ((state.get('accountBalances') or {}).get('accounts',[]),(state.get('multiRun') or {}).get('accounts',[])):
        for row in rows:
            if not isinstance(row,dict):continue
            source=sources.get(_code(row.get('allyCode')))
            revision=row.get('snapshotRevision') or row.get('balanceRevision')
            same=source and revision and revision==source[0].get('snapshotRevision') and row.get('serverTime')==source[0].get('serverTime')
            metadata=_for_profile(source[1],row,catalogue) if same else _unknown('cached-snapshot-identity-mismatch')
            apply(row,metadata)
    return totals
