"""Read the current player's daily Coliseum shard standing, without an account refresh."""
import math
import re

import coliseum_roster
from protocol import decode, field


# The shard board includes the numeric shard before the zero-based Era day.
# Other Coliseum boards omit it. Era IDs themselves contain underscores.
_SHARD = re.compile(r'COLISEUM_(.+)_(\d+)_(\d+)(?::\w*)?', re.ASCII)


def _unverified(reason, *, current_day=False):
    return dict(verified=False, currentDay=current_day, rank=None, score=None, tier=None,
                positiveScore=False, reason=reason)


def _same_window(session, context, now):
    # LeaderboardStatus has no player ID. It belongs to the signed-in player,
    # so check the held identity on both sides of the read.
    initial = getattr(session, '_initial', None)
    player = context.get('player')
    if not isinstance(initial, dict) or not isinstance(player, str) or not player:
        return False
    if initial.get(1) != [player.encode()] or type(context.get('dayIndex')) is not int:
        return False
    clock = getattr(session, 'server_time', now)
    if any(type(t) not in (int, float) or not math.isfinite(t) for t in (now, clock)):
        return False
    current = coliseum_roster.status(initial, max(now, clock))
    return bool(current.get('eraId')) and all(
        context.get(key) == current[key] for key in ('eraId', 'dayIndex', 'boss', 'closesAt'))


def _message(values):
    if len(values) != 1 or not isinstance(values[0], bytes):
        raise ValueError('Missing or ambiguous leaderboard field')
    return values[0]


def _number(status, tag):
    # Native LeaderboardStatus fields are optional int32s with default zero.
    values = status.get(tag, [0])
    if len(values) != 1 or type(values[0]) is not int or not 0 <= values[0] <= 0x7fffffff:
        raise ValueError('Invalid leaderboard number')
    return values[0]


def _standing(reply, context):
    matches = []
    for raw in reply.get(5, []):
        if not isinstance(raw, bytes):
            raise ValueError('Invalid leaderboard data')
        board = decode(raw)
        match = _SHARD.fullmatch(_message(board.get(1, [])).decode('utf8'))
        if match and match[1] == context['eraId'] and int(match[3]) == context['dayIndex']:
            matches.append(board)
    if len(matches) != 1:
        return _unverified('No unique Coliseum shard leaderboard for the current Era day')
    # Only field 3 is the signed-in player's status. The top players in
    # field 2 and the obsolete response-level status do not prove an entry.
    values = matches[0].get(3, [])
    if len(values) != 1:
        return _unverified('No unique current player standing on today’s leaderboard', current_day=True)
    status = decode(_message(values))
    rank, score, tier = (_number(status, tag) for tag in (1, 3, 5))
    if not rank:
        return _unverified('No current player rank on today’s leaderboard', current_day=True)
    return dict(verified=True, currentDay=True, rank=rank, score=score, tier=tier,
                positiveScore=score > 0, reason=None)


def lookup(session, context, now):
    """Read once. A ranked zero is a real standing, never a positive score."""
    try:
        if not _same_window(session, context, now):
            return _unverified('Coliseum account or active boss day could not be confirmed')
        reply = session.rpc('LeaderboardRpc', 'GetLeaderboard', field(1, 1) + field(5, 12))
        if not _same_window(session, context, now):
            return _unverified('Coliseum account or boss day changed during the lookup')
        if not isinstance(reply, dict):
            return _unverified('Coliseum leaderboard response was unavailable')
        return _standing(reply, context)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, IndexError, OverflowError):
        return _unverified('Coliseum leaderboard lookup could not be verified')
