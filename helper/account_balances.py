"""Read-only, compact balance snapshots for saved accounts."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import time,copy

from protocol import Session,decode,first,text
import session_store


def summary(profile):
    """Return only public account labels and balance fields, never session data."""
    result = {
        'allyCode': str(profile.get('allyCode') or ''),
        'name': str(profile.get('name') or 'SWGoH account'),
        'guild': str(profile.get('guild') or ''),
        'guildId': str(profile.get('guildId') or ''),
        'guildMemberLevel': profile.get('guildMemberLevel') if type(profile.get('guildMemberLevel')) is int else None,
        'portraitId': str(profile.get('portraitId') or ''),
        'level': int(profile.get('level') or 0),
        'highestGalacticPower': int(profile.get('highestGalacticPower') or profile.get('galacticPower') or 0),
        'currencies': [
            {'type': int(row.get('type') or 0), 'quantity': int(row.get('quantity') or 0)}
            for row in profile.get('currencies', [])
            if isinstance(row, dict)
        ],
        'energy': [
            {'type': int(row.get('type') or 0), 'current': int(row.get('current') or 0),
             'maximum': int(row.get('maximum') or 0),
             **{key:copy.deepcopy(row[key]) for key in ('regenSeconds','fullAt','overflow') if key in row}}
            for row in profile.get('energy', [])
            if isinstance(row, dict)
        ],
        'syncedAt': int(profile.get('syncedAt') or time.time()),
    }
    # This module is reloaded by the balance worker. Keep confirmed scene/feed
    # metadata here rather than relying on an install-time wrapper that reload
    # replaces. All fields come from this same completed account read.
    for key in ('serverTime','roster','rosterCount','snapshotRevision','balanceRevision','balanceSyncedAt','dailyResetAt','dailyResetVerified','dailyResetSource','dailyResetQuestIds','dailyResetReason','energyRefillQuotes','cantinaUnlockHistory','questToasts'):
        if key in profile:
            result[key] = copy.deepcopy(profile[key])
    return result


def fetch(accounts, active_profile=None, cached=None, max_age=120, progress=None, active_session=None, force=False):
    """Reuse fresh cache/current profile, querying only stale saved accounts."""
    now = int(time.time())
    cached = cached if isinstance(cached, dict) else {}
    rows = {}
    pending = []
    for account in accounts:
        code = str(account.get('allyCode') or '')
        if not code:
            continue
        active_code = str((active_profile or {}).get('allyCode') or '')
        if active_profile and code == active_code:
            if force and active_session:
                pending.append(account)
                continue
            else:
                rows[code] = summary(active_profile)
                continue
        old = cached.get(code)
        if not force and isinstance(old, dict) and now - int(old.get('syncedAt') or 0) < max_age:
            rows[code] = old
            continue
        pending.append(account)

    def read(account):
        code = str(account['allyCode'])
        if active_profile and code == str(active_profile.get('allyCode') or '') and active_session:
            session = active_session
        else:
            record = session_store.load(code)
            if not record:
                raise RuntimeError('No saved session')
            session = Session(record)
        session.connection_source = 'saved-game-session'
        session.saved_session = True
        profile = session.account(compact=True)
        # An active session can retain its older class after an idle feature
        # update. Read the same cached native field without another RPC.
        if not profile.get('portraitId'):
            profile['portraitId'] = text(decode(first(getattr(session, '_initial', {}),58,b'')),1)
        actual = str(profile.get('allyCode') or '').replace('-', '')
        if code != 'legacy' and actual != code:
            raise RuntimeError('Saved session identity did not match')
        # Account publication knows the manual offers, but its compact return
        # may omit them. Do not replace the all-account card with a summary
        # that loses those offers after a balance refresh. No extra RPC.
        if getattr(session,'_initial',None) and type(profile.get('serverTime')) in (int,float):
            from farming import refill_quote
            profile=dict(profile,energyRefillQuotes={kind:refill_quote(session._initial,kind,profile['serverTime'],apply_policy=False) for kind in (1,3,5,6,7)})
        return code, summary(profile)

    errors = {}
    if pending:
        with ThreadPoolExecutor(max_workers=len(pending), thread_name_prefix='swgoh-balance') as pool:
            futures = {pool.submit(read, account): account for account in pending}
            for future in as_completed(futures):
                account = futures[future]
                code = str(account['allyCode'])
                try:
                    key, value = future.result()
                    rows[key] = value
                except Exception as exc:
                    # Keep technical/session details private; preserve a stale value if available.
                    errors[code] = 'Could not refresh this account; reconnect it if its saved session expired.'
                    if isinstance(cached.get(code), dict):
                        rows[code] = cached[code]
                if progress:
                    progress(len(rows) + len(errors), len(accounts), account.get('name') or code)
    result = []
    for account in accounts:
        code = str(account.get('allyCode') or '')
        if code in rows:
            result.append(rows[code])
        else:
            result.append({'allyCode': code, 'name': account.get('name') or 'SWGoH account',
                           'error': errors.get(code, 'No saved session for this account.')})
    return {'accounts': result, 'syncedAt': now}
